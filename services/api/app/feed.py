"""The news feed: everything new, newest first, mixed so that one kind or one merchant never fills the page. "For you" is in feed_personal.py, and falls back on this.

It keeps no copies. Each group below reads its own records with its own public condition, so a sold harvest or a suspended merchant is gone at once.
Nobody can pay for a place. This order knows only the age of a post, the kinds already on the page, and what people chose themselves."""
from __future__ import annotations

import base64
import binascii
import json
import re
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any, NamedTuple
from uuid import UUID

from . import pictures
from .batch import Faults, each
from .db import Db, transaction
from .errors import invalid
from .notify import notify
from .search import OPEN

FOLLOWED = "(select f.organisation_id from app.follows f where f.user_id = %(u)s)"
LIVE_ORG = "o.status = 'active'"


class Group(NamedTuple):
    kind: str           # the kind of card, and the name used in feed_marks and feed_removed
    show: str           # the choice above the feed that brings it
    flag: str | None    # the feature that must be on
    source: str         # tables, with the public condition inside
    where: str
    at: str
    org: str = "null::uuid"
    country: str = "true"       # true when it is about the country %(c)s
    sector: str = "false"       # true when it is in one of the person's industries, %(s)s
    general: str = "true"       # true when it is for every industry, so choosing industries never hides it
    id: str = "x.id"


def _opportunity(category: str, show: str) -> Group:
    # A tender only fits some industries. Money, jobs and training are of use to anyone in the country.
    return Group("opportunity", show, "opportunities", "app.opportunities o", f"{OPEN} and o.first_published_at is not null and o.category = '{category}'", "o.first_published_at", "o.submitted_by_org", "o.country_code = %(c)s",
                 "exists (select 1 from app.opportunity_sectors y where y.opportunity_id = o.id and y.sector_id = any(%(s)s))", "false" if category == "procurement" else "true", "o.id")


def _offer(kind: str, view: str, flag: str, sector: str, general: str = "false", country: str = "x.country_code = %(c)s") -> Group:
    return Group(kind, "offers", flag, f"app.feed_offers n join app.{view} x on x.id = n.item_id", f"n.kind = '{kind}'", "n.shown_at", "n.organisation_id", country, sector, general, "n.item_id")


def _by(what: str) -> str:
    return f"exists (select 1 from app.company_sectors y where y.organisation_id = {what} and y.sector_id = any(%(s)s))"


GROUPS: dict[str, Group] = {
    "tenders": _opportunity("procurement", "tenders"), "funding": _opportunity("funding", "funding"), "support": _opportunity("support_programme", "funding"), "jobs": _opportunity("work", "jobs"),
    "trade": _opportunity("trade", "trade"), "projects": _opportunity("community_project", "trade"),
    "produce": _offer("produce", "public_produce", "farming", "'agriculture' = any(%(k)s)", country="(x.country_code = %(c)s or %(c)s = any(x.exports_to))"),
    "products": _offer("product", "public_products", "companies", "x.sector_id = any(%(s)s)", "x.sector_id is null", "(x.country_code = %(c)s or %(c)s = any(x.delivers_to))"),
    "transport": _offer("transport", "public_transport", "transport", "'logistics' = any(%(k)s)", country="%(c)s in (x.country_code, x.from_country, x.to_country)"),
    "mining": _offer("extractive", "public_extractives", "extractives", "x.field = any(%(k)s)"),
    "stories": Group("story", "news", "stories", "app.stories x join app.organisations o on o.id = x.organisation_id", f"x.status = 'live' and x.kind <> 'tutorial' and {LIVE_ORG}", "x.published_at", "x.organisation_id", "o.country_code = %(c)s", _by("x.organisation_id")),
    "tutorials": Group("story", "learn", "stories", "app.stories x join app.organisations o on o.id = x.organisation_id", f"x.status = 'live' and x.kind = 'tutorial' and {LIVE_ORG}", "x.published_at", "x.organisation_id", "true", _by("x.organisation_id")),
    "headlines": Group("headline", "news", None, "app.headlines x", "x.status = 'live' and x.published_at > now() - interval '21 days'", "x.published_at", country="(x.country_code is null or x.country_code = %(c)s)", sector="x.sector_id = any(%(s)s)", general="x.sector_id is null"),
    "work": Group("showcase", "work", "showcases", "app.showcases x join app.organisations o on o.id = x.organisation_id", f"x.status = 'live' and {LIVE_ORG}", "x.published_at", "x.organisation_id", "x.country_code = %(c)s", _by("x.organisation_id")),
    "events": Group("event", "events", "events", "app.feed_offers n join app.events x on x.id = n.item_id", "n.kind = 'event' and x.status = 'published' and x.starts_at > now() and app.org_active(x.organisation_id)", "n.shown_at", "n.organisation_id", "(x.country_code is null or x.country_code = %(c)s)", id="n.item_id"),
    "campaigns": Group("campaign", "learn", "campaigns", "app.campaigns x join app.organisations o on o.id = x.organisation_id", f"x.status = 'live' and current_date between x.starts_on and x.ends_on and {LIVE_ORG}", "x.reviewed_at", "x.organisation_id", "x.country_code = %(c)s"),
}
LESSONS = "lessons"  # these do not age. Each day starts at another one, so that every lesson has its turn
SHOWS = (*dict.fromkeys(g.show for g in GROUPS.values()),)
STEP, OLDEST, LESSON_AGE, LESSON_STEP = 12, 120, 18, 40  # hours. Each card already taken from a group makes its next one wait this much longer
A_MERCHANT = 2  # cards of one merchant on a page. The rest is folded into the last of them


class Person(NamedTuple):
    id: UUID
    country: str | None
    sectors: list[UUID]     # the chosen industries with their parts and what they are part of
    codes: list[str]
    follows: int


async def person(db: Db, uid: UUID) -> Person:
    async with db.system():
        chosen = await db.all("select distinct x.id, x.code from app.user_sectors u join app.sectors s on s.id = u.sector_id join app.sectors x on x.id in (s.id, s.parent_id) or x.parent_id = s.id where u.user_id = %(u)s", u=uid)
        return Person(uid, await db.val("select country_code from app.user_profiles where user_id = %(u)s", u=uid), [r["id"] for r in chosen], [r["code"] for r in chosen], await db.val("select count(*) from app.follows where user_id = %(u)s", u=uid))


# ---------- Where someone is in the feed ----------
class Place(NamedTuple):
    day: date                       # decides the order of the lessons, so a feed that is read past midnight stays in order
    after: dict[str, tuple[Any, UUID]]


def read_cursor(text: str | None) -> Place:
    if not text:
        return Place(datetime.now(UTC).date(), {})
    try:
        d = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
        after: dict[str, tuple[Any, UUID]] = {}
        for g, (at, i) in d["g"].items():
            if g == LESSONS and re.fullmatch(r"[0-9a-f]{32}", at):
                after[g] = (at, UUID(i))
            elif g in GROUPS:
                when = datetime.fromisoformat(at)
                if when.tzinfo is None:
                    raise ValueError("no time zone")
                after[g] = (when, UUID(i))
            else:
                raise ValueError("unknown group")
        return Place(date.fromisoformat(d["d"]), after)
    except (ValueError, KeyError, TypeError, AttributeError, binascii.Error, RecursionError) as e:
        raise invalid("cursor", "Start again from the top of the feed.") from e


def write_cursor(p: Place) -> str:
    d = {"d": p.day.isoformat(), "g": {g: [at if isinstance(at, str) else at.isoformat(), str(i)] for g, (at, i) in p.after.items()}}
    return base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).decode().rstrip("=")


# ---------- What is next in each group ----------
async def _rows(db: Db, names: Iterable[str], place: Place, most: int, who: Person | None, view: str, country: str | None, skip: list[UUID]) -> dict[str, list[dict[str, Any]]]:
    params: dict[str, Any] = {"n": most, "c": country, "u": who.id if who else None, "s": who.sectors if who else [], "k": who.codes if who else [], "skip": skip}
    mine = {"mc": who.country if who else None}
    parts = []
    for name in names:
        if name == LESSONS:
            pos = "md5(a.id::text || %(day)s)"
            cond = ["a.kind = 'lesson'", "a.status = 'published'", "a.access = 'public'", _kept("lesson", "a.id", "null::uuid", who)]
            if who:
                cond.append("not exists (select 1 from app.learning_progress l where l.user_id = %(u)s and l.article_id = a.id)")
            if skip:
                cond.append("a.id <> all(%(skip)s)")
            if name in place.after:
                cond.append(f"({pos}, a.id) > (%(at_{name})s, %(id_{name})s)")
                params |= {f"at_{name}": place.after[name][0], f"id_{name}": place.after[name][1]}
            params["day"] = place.day.isoformat()
            parts.append(f"(select '{name}' as grp, a.id, null::timestamptz as at, {pos} as pos, null::uuid as org, false as fits from app.articles a where {' and '.join(cond)} order by 4, 2 limit %(n)s)")
            continue
        g = GROUPS[name]
        cond = [g.where, _kept(g.kind, g.id, g.org, who)]
        if country:
            cond.append(g.country)
        if skip:
            cond.append(f"{g.id} <> all(%(skip)s)")
        if view == "following":
            cond.append(f"{g.org} in {FOLLOWED}")
        elif view == "for_you" and who:
            near = [g.country.replace("%(c)s", "%(mc)s")] if who.country else []
            fit = [f"({g.sector} or {g.general})"] if who.sectors else []
            if near or fit:
                cond.append(f"({g.org} in {FOLLOWED} or ({' and '.join(near + fit)}))")
        if name in place.after:
            cond.append(f"({g.at}, {g.id}) < (%(at_{name})s, %(id_{name})s)")
            params |= {f"at_{name}": place.after[name][0], f"id_{name}": place.after[name][1]}
        parts.append(f"(select '{name}' as grp, {g.id} as id, {g.at} as at, null::text as pos, {g.org} as org, {g.sector if who and who.sectors else 'false'} as fits from {g.source} where {' and '.join(cond)} order by {g.at} desc, {g.id} desc limit %(n)s)")
    found: dict[str, list[dict[str, Any]]] = {n: [] for n in names}
    if parts:
        for r in await db.all(" union all ".join(parts), **params, **mine):
            found[r["grp"]].append(r)
    for name, rows in found.items():  # a union promises no order
        rows.sort(key=(lambda r: (r["pos"], r["id"])) if name == LESSONS else (lambda r: (r["at"], r["id"])), reverse=name != LESSONS)
    return found


def _kept(kind: str, item: str, org: str, who: Person | None) -> str:
    out = f"not exists (select 1 from app.feed_removed r where r.kind = '{kind}' and r.item_id = {item})"
    if who:
        out += f" and not exists (select 1 from app.feed_marks m where m.user_id = %(u)s and m.mark = 'hidden' and ((m.kind = '{kind}' and m.item_id = {item}) or (m.kind = 'merchant' and m.item_id = {org})))"
    return out


def weave(groups: dict[str, list[dict[str, Any]]], size: int, now: datetime, fold: bool = True) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Picks the cards of one page, and says how many of each group were used. Inside a group the order never changes, so the next page can go on from there."""
    used, taken, shown, last = Counter[str](), Counter[str](), Counter[UUID](), {}
    out: list[dict[str, Any]] = []
    while len(out) < size:
        best: tuple[float, str] | None = None
        for name, rows in groups.items():
            while fold and used[name] < len(rows) and (org := rows[used[name]]["org"]) and shown[org] >= A_MERCHANT:
                last[org]["more"] = last[org].get("more", 0) + 1
                used[name] += 1
            if used[name] < len(rows):
                at = rows[used[name]]["at"]
                score = LESSON_AGE + LESSON_STEP * taken[name] if at is None else min((now - at).total_seconds() / 3600, OLDEST) + STEP * taken[name]
                if best is None or score < best[0]:
                    best = (score, name)
        if best is None:
            break
        name = best[1]
        card = dict(groups[name][used[name]])
        used[name] += 1
        taken[name] += 1
        if card["org"]:
            shown[card["org"]] += 1
            last[card["org"]] = card
        out.append(card)
    return out, dict(used)


# ---------- The cards ----------
PICTURE = "(select json_build_object('path', m.path, 'about', m.about) from app.media m where m.{0} = {1} and m.kind = 'picture' and m.status = 'shown' order by m.sort, m.created_at limit 1) as picture"
MERCHANT = "o.id as org_id, o.name as org_name, case when c.published then c.slug end as org_page, o.verification_level as org_level, o.institution_status as org_status"
WHO = "join app.organisations o on o.id = {0}.organisation_id and o.status = 'active' join app.company_profiles c on c.organisation_id = o.id"
OFFER = "x.organisation_id as org_id, x.company as org_name, x.slug as org_page, x.verification_level as org_level, x.price_from::float8 as price_from, x.currency, x.price_unit"
# Every one repeats its public condition, because saved cards are read again long after they were in the feed.
CARDS: dict[str, str] = {
    "opportunity": f"""select o.id, o.category as detail, o.type, o.title, left(o.description, 240) as text, '/opportunities/' || o.id as link, o.first_published_at as at, o.country_code, coalesce(o.location, g.name) as place, o.closes_at, o.status, o.official, o.buyer_name as buyer, o.value_min::float8 as value_min, o.value_max::float8 as value_max, o.currency,
        s.id as org_id, s.name as org_name, p.slug as org_page, s.verification_level as org_level from app.opportunities o left join app.country_regions g on g.id = o.region_id left join app.organisations s on s.id = o.submitted_by_org and s.status = 'active' left join app.company_profiles p on p.organisation_id = s.id and p.published where o.id = any(%(i)s) and {OPEN}""",
    "story": f"select x.id, x.kind as detail, x.title, x.summary as text, '/news/' || x.slug as link, x.published_at as at, o.country_code, x.minutes, x.promotes as sells, x.source_url, {MERCHANT}, {PICTURE.format('story_id', 'x.id')} from app.stories x {WHO.format('x')} where x.id = any(%(i)s) and x.status = 'live'",
    "showcase": f"select x.id, x.stage as detail, x.title, left(x.summary, 240) as text, '/work/' || x.slug as link, x.published_at as at, x.country_code, x.place, {MERCHANT}, {PICTURE.format('showcase_id', 'x.id')} from app.showcases x {WHO.format('x')} where x.id = any(%(i)s) and x.status = 'live'",
    "produce": f"select x.id, x.kind as detail, x.name as title, left(x.description, 240) as text, '/farmers/' || x.id as link, n.shown_at as at, x.country_code, x.town as place, x.quantity::float8 as quantity, x.unit, x.available_from, true as sells, {OFFER}, {PICTURE.format('produce_id', 'x.id')} from app.public_produce x left join app.feed_offers n on n.kind = 'produce' and n.item_id = x.id where x.id = any(%(i)s)",
    "product": f"select x.id, x.condition as detail, x.name as title, left(x.description, 240) as text, '/products/' || x.id as link, n.shown_at as at, x.country_code, x.city as place, x.international, true as sells, {OFFER}, {PICTURE.format('offering_id', 'x.id')} from app.public_products x left join app.feed_offers n on n.kind = 'product' and n.item_id = x.id where x.id = any(%(i)s)",
    "transport": f"select x.id, x.mode as detail, x.title, left(x.description, 240) as text, '/transport/' || x.id as link, n.shown_at as at, x.country_code, nullif(concat_ws(' to ', x.from_place, nullif(x.to_place, x.from_place)), '') as place, true as sells, {OFFER} from app.public_transport x left join app.feed_offers n on n.kind = 'transport' and n.item_id = x.id where x.id = any(%(i)s)",
    "extractive": f"select x.id, x.activity as detail, x.title, left(x.description, 240) as text, '/mining-oil-gas/' || x.id as link, n.shown_at as at, x.country_code, x.place, true as sells, {OFFER} from app.public_extractives x left join app.feed_offers n on n.kind = 'extractive' and n.item_id = x.id where x.id = any(%(i)s)",
    "event": "select x.id, x.kind as detail, x.title, left(x.description, 240) as text, '/events/' || x.id as link, n.shown_at as at, x.country_code, x.location as place, x.starts_at, x.timezone, x.sponsor_name as sponsor, o.id as org_id, o.name as org_name, case when c.published then c.slug end as org_page, o.verification_level as org_level from app.events x left join app.feed_offers n on n.kind = 'event' and n.item_id = x.id left join app.organisations o on o.id = x.organisation_id left join app.company_profiles c on c.organisation_id = o.id where x.id = any(%(i)s) and x.status = 'published' and x.starts_at > now() and app.org_active(x.organisation_id)",
    "campaign": f"select x.id, x.topic as detail, x.title, x.summary as text, '/campaigns/' || x.slug as link, x.reviewed_at as at, x.country_code, o.name as sponsor, {MERCHANT} from app.campaigns x {WHO.format('x')} where x.id = any(%(i)s) and x.status = 'live' and current_date between x.starts_on and x.ends_on",
    "lesson": "select a.id, a.topic as detail, a.title, a.summary as text, '/learn/' || a.slug as link, a.minutes from app.articles a where a.id = any(%(i)s) and a.kind = 'lesson' and a.status = 'published' and a.access = 'public'",
    "headline": "select x.id, x.title, x.why as text, x.url as link, x.published_at as at, x.country_code, x.source_name as source, x.happened_on from app.headlines x where x.id = any(%(i)s) and x.status = 'live'",
}


async def cards(db: Db, wanted: list[tuple[str, UUID]], show_pictures: bool) -> dict[tuple[str, UUID], dict[str, Any]]:
    """The cards that the public may see now. The others are simply missing."""
    out: dict[tuple[str, UUID], dict[str, Any]] = {}
    for kind in dict.fromkeys(k for k, _ in wanted):
        for r in await db.all(CARDS[kind], i=[i for k, i in wanted if k == kind]):
            org = {k: r.pop(f"org_{k}", None) for k in ("id", "name", "page", "level", "status")}
            p = r.pop("picture", None)
            r["picture"] = {"url": pictures.address(p["path"], small=True), "about": p["about"]} if p and show_pictures else None
            r["merchant"] = org if org["id"] else None
            if text := " ".join((r.get("text") or "").split()):  # one paragraph, cut after a whole word
                r["text"] = "" if text == " ".join(r["title"].split()) else text.rsplit(" ", 1)[0] + "…" if len(r["text"]) == 240 else text
            out[kind, r["id"]] = {"key": f"{kind}:{r['id']}", "kind": kind, **{k: v for k, v in r.items() if v is not None or k in ("at", "picture", "merchant")}}
    return out


def kind_of(group: str) -> str:
    return GROUPS[group].kind if group in GROUPS else "lesson"


async def dress(db: Db, picked: list[dict[str, Any]], full: dict[tuple[str, UUID], dict[str, Any]], who: Person | None) -> list[dict[str, Any]]:
    """Adds to each card what is only about this person: saved, following, and why it is here."""
    followed = {r["organisation_id"] for r in await db.all("select organisation_id from app.follows where user_id = %(u)s and organisation_id = any(%(o)s)", u=who.id, o=[p["org"] for p in picked if p["org"]])} if who else set()
    saved = await saved_keys(db, who.id, list(full)) if who else set()
    items = []
    for p in picked:
        key = (kind_of(p["grp"]), p["id"])
        if c := full.get(key):
            why = p.get("why")
            if why is None:
                why = [] if not who else [t for t in (f"You follow {c['merchant']['name']}" if p["org"] in followed and c["merchant"] else None, "In one of your industries" if p["fits"] else None, "In your country" if who.country and c.get("country_code") == who.country else None) if t]
            if c["merchant"]:
                c["merchant"]["following"] = p["org"] in followed
            items.append({**c, "more": p.get("more", 0), "why": why, "saved": key in saved})
    return items


async def page(db: Db, names: list[str], *, size: int, cursor: str | None, who: Person | None, view: str, country: str | None, show_pictures: bool, skip: list[UUID] | None = None) -> dict[str, Any]:
    """Reads past row-level security so that the indexes work. Every group and every card names its own public condition."""
    place, most, now = read_cursor(cursor), size * 2 + 1, datetime.now(UTC)
    if view == "following":
        names = [n for n in names if n not in (LESSONS, "headlines")]
    async with db.system():
        groups = await _rows(db, names, place, most, who, view, country, skip or [])
        picked, used = weave(groups, size, now, fold=view != "following")
        items = await dress(db, picked, await cards(db, [(kind_of(p["grp"]), p["id"]) for p in picked], show_pictures), who)
    after = place.after | {n: (r["pos"] if n == LESSONS else r["at"], r["id"]) for n, k in used.items() if k for r in [groups[n][k - 1]]}
    left = any(used.get(n, 0) < len(rows) or len(rows) == most for n, rows in groups.items())
    return {"items": items, "next": write_cursor(Place(place.day, after)) if left else None}


async def saved_keys(db: Db, uid: UUID, keys: list[tuple[str, UUID]]) -> set[tuple[str, UUID]]:
    ids = [i for _, i in keys]
    rows = await db.all("""select kind, item_id from app.feed_marks where user_id = %(u)s and mark = 'saved' and item_id = any(%(i)s)
        union all select 'opportunity', opportunity_id from app.saved_opportunities where user_id = %(u)s and organisation_id is null and stage <> 'dismissed' and opportunity_id = any(%(i)s)""", u=uid, i=ids)
    return {(r["kind"], r["item_id"]) for r in rows}


# ---------- Background work ----------
FIRST_SEEN = {"produce": ("public_produce", "farm_produce"), "product": ("public_products", "company_offerings"), "transport": ("public_transport", "transport_services"), "extractive": ("public_extractives", "extractives_adverts")}


async def notice_offers() -> int:
    """Writes down the moment an offer or event is first public. It then stays the same, whatever the merchant changes."""
    n = 0
    async with transaction() as db:
        for kind, (view, table) in FIRST_SEEN.items():
            n += await db.run(f"insert into app.feed_offers (kind, item_id, organisation_id) select '{kind}', x.id, x.organisation_id from app.{view} x where not exists (select 1 from app.feed_offers n where n.kind = '{kind}' and n.item_id = x.id) on conflict do nothing")  # noqa: S608 - names come from code
            await db.run(f"delete from app.feed_offers n where n.kind = '{kind}' and not exists (select 1 from app.{table} x where x.id = n.item_id)")  # noqa: S608
        n += await db.run("insert into app.feed_offers (kind, item_id, organisation_id) select 'event', x.id, x.organisation_id from app.events x where x.status = 'published' and x.starts_at > now() and not exists (select 1 from app.feed_offers n where n.kind = 'event' and n.item_id = x.id) on conflict do nothing")
        await db.run("delete from app.feed_offers n where n.kind = 'event' and not exists (select 1 from app.events x where x.id = n.item_id)")
    return n


def _news(names: Iterable[str]) -> str:
    return " union all ".join(f"select '{GROUPS[n].kind}' as kind, {GROUPS[n].id} as id, {GROUPS[n].org} as org, {GROUPS[n].at} as at from {GROUPS[n].source} where {GROUPS[n].where} and {GROUPS[n].at} >= %(a)s and {GROUPS[n].at} < %(b)s and {GROUPS[n].org} is not null" for n in names)


MORNING = 5  # UTC, which is 07:00 in South Africa


async def tell_followers(now: datetime | None = None) -> int:
    """One message a day at most, only to people who follow a merchant that posted something since the morning before."""
    now = now or datetime.now(UTC)
    if now.hour < MORNING:
        return 0
    until = now.replace(hour=MORNING, minute=0, second=0, microsecond=0)
    key = f"followed:{until.date()}"
    async with transaction() as db:
        on = {r["key"] for r in await db.all("select key from feature_flags where enabled")}
        if "feed" not in on:
            return 0
        names = [n for n, g in GROUPS.items() if g.org != "null::uuid" and (g.flag is None or g.flag in on)]
        people = await db.all(f"""with news as ({_news(names)})
            select f.user_id, count(*) as n, count(distinct x.org) as merchants, (array_agg(distinct o.name))[1:3] as names
            from news x join app.follows f on f.organisation_id = x.org join app.organisations o on o.id = x.org and o.status = 'active' join app.users u on u.id = f.user_id and u.status = 'active'
            where not exists (select 1 from app.feed_removed r where r.kind = x.kind and r.item_id = x.id)
              and not exists (select 1 from app.feed_marks m where m.user_id = f.user_id and m.mark = 'hidden' and ((m.kind = x.kind and m.item_id = x.id) or (m.kind = 'merchant' and m.item_id = x.org)))
              and not exists (select 1 from app.notifications d where d.user_id = f.user_id and d.dedupe_key = %(k)s)
            group by f.user_id""", a=until - timedelta(days=1), b=until, k=key)  # noqa: S608

    async def tell(db: Db, p: dict[str, Any]) -> None:
        title = f"New from {p['names'][0]}" if p["merchants"] == 1 else f"New from {p['merchants']} merchants you follow"
        body = f"{p['n']} new {'post' if p['n'] == 1 else 'posts'}" + ("" if p["merchants"] == 1 else f" from {', '.join(p['names'])}{' and others' if p['merchants'] > 3 else ''}") + "."
        await notify(db, p["user_id"], "following", title, body, "/feed?view=following", key)
    faults = Faults()
    n = await each(faults, "follower", people, tell)
    faults.report()
    return n

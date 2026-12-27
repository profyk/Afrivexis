"""Takes one change from the queue and works out who fits. Each step is a short transaction, so several copies of the worker never wait long for each other."""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable
from datetime import date
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from . import rules
from .db import Db, transaction
from .words import Reader

log = logging.getLogger("afrivexis.match")
LOOK_AT = 2000       # the most records compared for one change, so a popular word never slows down everybody else
A_NEED, AN_OFFER = 50, 200  # the most matches that one change can make
FULL = 100           # a need with so many open matches gets no more
ON = "select enabled from feature_flags where key = 'business_matching'"
NEED = "id, kind, organisation_id, country_code, from_country, names, terms, head, sectors, facts, version"
OFFER = "id, kind, organisation_id, country_code, names, terms, head, sectors, reach, anywhere, facts, international"


class Known:
    """Words, industries and links between them. They rarely change, so they are read once in five minutes."""
    reader: Reader
    parents: dict[str, str | None]
    links: set[tuple[str, str]]
    codes: dict[UUID, str]
    at = float("-inf")

    async def fresh(self) -> Known:
        if time.monotonic() - self.at > 300:
            async with transaction() as db:
                self.reader = Reader({r["word"]: r["means"] for r in await db.all("select word, means from match_words")})
                rows = await db.all("select s.id, s.code, p.code as parent from sectors s left join sectors p on p.id = s.parent_id")
                self.parents, self.codes = {r["code"]: r["parent"] for r in rows}, {r["id"]: r["code"] for r in rows}
                self.links = {(r["a"], r["b"]) for r in await db.all("select a.code as a, b.code as b from sector_links l join sectors a on a.id = l.sector_id join sectors b on b.id = l.needs_id")}
            self.at = time.monotonic()
        return self


known = Known()


async def _around(db: Db, k: Known, orgs: Iterable[UUID]) -> rules.Around:
    goals: dict[Any, dict[str, list[str]]] = {}
    for r in await db.all("select organisation_id, goal, countries from business_goals where organisation_id = any(%(o)s)", o=list(set(orgs))):
        goals.setdefault(r["organisation_id"], {})[r["goal"]] = r["countries"]
    return rules.Around(k.parents, k.links, goals)


def as_need(r: dict[str, Any]) -> rules.Need:
    return rules.Need(r["kind"], r["organisation_id"], r["country_code"], r["from_country"], r["names"], r["terms"], r["head"], r["sectors"], r["facts"])


def as_offer(r: dict[str, Any]) -> rules.Offer:
    return rules.Offer(r["kind"], r["organisation_id"], r["country_code"], r["names"], r["terms"], r["head"], r["sectors"], r["reach"], r["anywhere"], r["facts"])


async def _again(db: Db, needs: Iterable[UUID]) -> None:
    await db.run("""insert into match_queue (kind, item_id) select 'need', x from unnest(%(n)s::uuid[]) x order by x
        on conflict (kind, item_id) do update set version = match_queue.version + 1, free_at = now()""", n=list(set(needs)))


# A dismissed match comes back only when the need itself changed.
SAVE = """insert into business_matches (need_id, buyer_org, seller_org, offer_kind, offer_id, points, closeness, reasons, rules_version, need_version, near)
    select %(need)s, %(buyer)s, %(seller)s, %(kind)s, %(offer)s, %(points)s, %(closeness)s, %(reasons)s, %(rules)s, %(version)s, %(near)s
    on conflict (need_id, seller_org) do update set offer_kind = excluded.offer_kind, offer_id = excluded.offer_id, points = excluded.points, closeness = excluded.closeness, reasons = excluded.reasons,
      rules_version = excluded.rules_version, need_version = excluded.need_version, near = excluded.near, state = 'open', updated_at = now(),
      buyer_state = case when business_matches.buyer_state = 'dismissed' and business_matches.need_version < excluded.need_version then 'new' else business_matches.buyer_state end,
      seller_state = case when business_matches.seller_state = 'dismissed' and business_matches.need_version < excluded.need_version then 'new' else business_matches.seller_state end
    where business_matches.state = 'gone' or business_matches.need_version < excluded.need_version or business_matches.offer_id = excluded.offer_id or business_matches.points < excluded.points"""


def _row(need: dict[str, Any], offer: dict[str, Any], r: rules.Result) -> dict[str, Any]:
    return {"need": need["id"], "buyer": need["organisation_id"], "seller": offer["organisation_id"], "kind": offer["kind"], "offer": offer["id"], "points": r.points, "closeness": r.closeness,
            "reasons": Jsonb(r.reasons), "rules": rules.VERSION, "version": need["version"], "near": r.near}


async def need(item: UUID) -> int:
    k = await known.fresh()
    async with transaction() as db:  # first the record, then the search: when a need and an offer arrive together, at least one of the two sees the other
        n = await db.one("""select n.id, n.kind, n.organisation_id, n.country_code, n.from_country, n.title, n.details, n.sector_id, n.amount::float8 as amount, n.unit, n.budget::float8 as budget, n.currency, n.needed_by, n.version, n.look
            from business_needs n join organisations o on o.id = n.organisation_id and o.status = 'active' where n.id = %(i)s and n.state = 'open' and n.visibility <> 'private' and n.expires_on >= current_date""", i=item)
        read = k.reader.read(n["title"], n["details"]) if n else None
        if not n or not read or not (read.names or n["kind"] == "transport"):
            await db.run("delete from match_needs where id = %(i)s", i=item)
            return await db.run("update business_matches set state = 'gone', updated_at = now() where need_id = %(i)s and state = 'open'", i=item)
        row = {"id": item, "kind": n["kind"], "organisation_id": n["organisation_id"], "country_code": n["country_code"], "from_country": n["from_country"], "names": read.names, "terms": read.terms, "head": read.head,
               "sectors": [k.codes[n["sector_id"]]] if n["sector_id"] in k.codes else [], "version": n["version"],
               "facts": {"amount": n["amount"], "unit": n["unit"], "budget": n["budget"], "currency": n["currency"], "needed_by": n["needed_by"].isoformat() if n["needed_by"] else None, "look": n["look"]}}
        await db.run(f"""insert into match_needs ({NEED}) values (%(id)s, %(kind)s, %(organisation_id)s, %(country_code)s, %(from_country)s, %(names)s, %(terms)s, %(head)s, %(sectors)s, %(facts)s, %(version)s)
            on conflict (id) do update set kind = excluded.kind, organisation_id = excluded.organisation_id, country_code = excluded.country_code, from_country = excluded.from_country, names = excluded.names, terms = excluded.terms,
              head = excluded.head, sectors = excluded.sectors, facts = excluded.facts, version = excluded.version, read_at = now()""", **{**row, "facts": Jsonb(row["facts"])})  # noqa: S608 - names come from code
    async with transaction() as db:
        fits = """o.kind = 'transport' and ((o.facts->>'from_country' = %(f)s and o.facts->>'to_country' = %(c)s) or (o.facts->>'from_country' = %(c)s and o.facts->>'to_country' = %(f)s))""" if n["kind"] == "transport" \
            else "o.terms && %(t)s::text[] and o.kind = any(%(k)s) and (o.anywhere or o.country_code = %(c)s or %(c)s = any(o.reach))"
        offers = await db.all(f"""select {', '.join('o.' + c for c in OFFER.split(', '))} from match_offers o where {fits} and o.organisation_id <> %(o)s
            and not exists (select 1 from organisation_blocks b where (b.organisation_id, b.blocked_org) in ((o.organisation_id, %(o)s), (%(o)s, o.organisation_id))) order by o.international, (o.country_code = %(c)s) desc, o.id limit %(n)s""",  # noqa: S608
            t=[read.head], k=["service"] if n["kind"] == "service" else ["product", "produce"], c=n["country_code"], f=n["from_country"], o=n["organisation_id"], n=LOOK_AT)
        around = await _around(db, k, [n["organisation_id"], *(o["organisation_id"] for o in offers)])
    best = await asyncio.to_thread(_best_offers, row, offers, around)
    async with transaction() as db:
        await db.many(SAVE, [_row(row, o, r) for o, r in sorted(best, key=lambda x: x[0]["organisation_id"])])
        await db.run("update business_matches set state = 'gone', updated_at = now() where need_id = %(i)s and state = 'open' and not (seller_org = any(%(s)s))", i=item, s=[o["organisation_id"] for o, _ in best])
    return len(best)


def _best_offers(n: dict[str, Any], offers: list[dict[str, Any]], around: rules.Around) -> list[tuple[dict[str, Any], rules.Result]]:
    """The best offer of each business, and then the best businesses."""
    mine, best = as_need(n), {}
    for o in offers:
        r = rules.compare(mine, as_offer(o), around, date.today())
        if r and (o["organisation_id"] not in best or r.points > best[o["organisation_id"]][1].points):
            best[o["organisation_id"]] = (o, r)
    return sorted(best.values(), key=lambda x: (x[1].near == "abroad", -x[1].points, str(x[0]["organisation_id"])))[:A_NEED]  # sellers abroad never take the place of one in Africa


async def offer(item: UUID) -> int:
    k = await known.fresh()
    async with transaction() as db:
        s = await db.one("""select id, kind, organisation_id, country_code, international, name, body, sector_id, reach, markets, from_country, to_country, both_ways, price_from::float8 as price_from, currency, price_unit, minimum_order, lead_time_days, quantity::float8 as quantity, unit
            from match_source where id = %(i)s""", i=item)
        if not s:
            await db.run("delete from match_offers where id = %(i)s", i=item)
            gone = await db.all("update business_matches set state = 'gone', updated_at = now() where offer_id = %(i)s and state = 'open' returning need_id", i=item)
            await _again(db, (r["need_id"] for r in gone))  # another offer of the same business may fit
            return 0
        read = k.reader.read(s["name"], s["body"] or "")
        sectors = [k.codes[s["sector_id"]]] if s["sector_id"] in k.codes else [r["code"] for r in await db.all("select s.code from company_sectors c join sectors s on s.id = c.sector_id where c.organisation_id = %(o)s order by s.code", o=s["organisation_id"])]
        row = {"id": item, "kind": s["kind"], "organisation_id": s["organisation_id"], "country_code": s["country_code"], "names": read.names, "terms": read.terms, "head": read.head, "sectors": sectors, "reach": s["reach"] or [], "anywhere": not s["reach"], "international": s["international"],
               "facts": {c: s[c] for c in ("name", "markets", "from_country", "to_country", "both_ways", "price_from", "currency", "price_unit", "minimum_order", "lead_time_days", "quantity", "unit", "international")}}
        await db.run(f"""insert into match_offers ({OFFER}) values (%(id)s, %(kind)s, %(organisation_id)s, %(country_code)s, %(names)s, %(terms)s, %(head)s, %(sectors)s, %(reach)s, %(anywhere)s, %(facts)s, %(international)s)
            on conflict (id) do update set kind = excluded.kind, organisation_id = excluded.organisation_id, country_code = excluded.country_code, names = excluded.names, terms = excluded.terms, head = excluded.head, sectors = excluded.sectors,
              reach = excluded.reach, anywhere = excluded.anywhere, facts = excluded.facts, international = excluded.international, read_at = now()""", **{**row, "facts": Jsonb(row["facts"])})  # noqa: S608
    async with transaction() as db:
        fits = """n.kind = 'transport' and ((n.from_country = %(f)s and n.country_code = %(g)s) or (n.from_country = %(g)s and n.country_code = %(f)s))""" if s["kind"] == "transport" \
            else "n.names && %(t)s::text[] and n.kind = %(k)s and (%(a)s or n.country_code = %(c)s or n.country_code = any(%(r)s))"
        needs = await db.all(f"""select {', '.join('n.' + c for c in NEED.split(', '))} from match_needs n where {fits} and n.organisation_id <> %(o)s
            and not exists (select 1 from organisation_blocks b where (b.organisation_id, b.blocked_org) in ((n.organisation_id, %(o)s), (%(o)s, n.organisation_id))) order by n.read_at desc limit %(n)s""",  # noqa: S608
            t=row["terms"], k="service" if s["kind"] == "service" else "product", a=row["anywhere"], c=s["country_code"], r=row["reach"], f=s["from_country"], g=s["to_country"], o=s["organisation_id"], n=LOOK_AT)
        around = await _around(db, k, [s["organisation_id"], *(n["organisation_id"] for n in needs)])
    best = await asyncio.to_thread(_best_needs, row, needs, around)
    async with transaction() as db:
        full = {r["need_id"] for r in await db.all("select need_id from business_matches where need_id = any(%(n)s) and state = 'open' and (near <> 'abroad' or %(a)s) group by need_id having count(*) >= %(f)s", a=s["international"], n=[n["id"] for n, _ in best], f=FULL)}
        await db.many(SAVE, [_row(n, row, r) for n, r in sorted(best, key=lambda x: x[0]["id"]) if n["id"] not in full])
        # Needs that this offer used to fit look for the next best offer.
        lost = await db.all("select need_id from business_matches where offer_id = %(i)s and state = 'open' and not (need_id = any(%(n)s))", i=item, n=[n["id"] for n, _ in best])
        await _again(db, (r["need_id"] for r in lost))
    return len(best)


def _best_needs(o: dict[str, Any], needs: list[dict[str, Any]], around: rules.Around) -> list[tuple[dict[str, Any], rules.Result]]:
    mine, today = as_offer(o), date.today()
    found = [(n, r) for n in needs if (r := rules.compare(as_need(n), mine, around, today))]
    return sorted(found, key=lambda x: (-x[1].points, str(x[0]["id"])))[:AN_OFFER]


async def organisation(item: UUID) -> int:
    """A business opened or closed its page, moved, was suspended or changed its goals: everything it needs and offers is looked at again."""
    async with transaction() as db:
        return await db.run("""insert into match_queue (kind, item_id) select kind, id from (select 'need' as kind, id from business_needs where organisation_id = %(o)s and state = 'open'
            union select 'need', id from match_needs where organisation_id = %(o)s union select 'offer', id from match_offers where organisation_id = %(o)s union select 'offer', id from match_source where organisation_id = %(o)s) x order by kind, id
            on conflict (kind, item_id) do update set version = match_queue.version + 1, free_at = now()""", o=item)


WORK = {"need": need, "offer": offer, "organisation": organisation}


async def next_change() -> bool:
    """Takes one line for two minutes. When this copy of the worker stops halfway, another one takes the line after that."""
    async with transaction() as db:
        if not await db.val(ON):
            return False
        q = await db.one("""update match_queue q set free_at = now() + interval '2 minutes' from (select kind, item_id from match_queue where free_at <= now() order by free_at limit 1 for update skip locked) x
            where q.kind = x.kind and q.item_id = x.item_id returning q.kind, q.item_id, q.version, q.tries""")
    if not q:
        return False
    try:
        await WORK[q["kind"]](q["item_id"])
    except Exception:  # noqa: BLE001 - one bad record must not stop the others
        log.exception("%s %s failed", q["kind"], q["item_id"])
        async with transaction() as db:  # later and later, and after eight times a person looks at it
            await db.run("update match_queue set tries = tries + 1, free_at = case when tries >= 7 then 'infinity' else now() + interval '1 minute' * power(2, tries) end where kind = %(k)s and item_id = %(i)s and version = %(v)s", k=q["kind"], i=q["item_id"], v=q["version"])
        return True
    async with transaction() as db:  # when it changed again in the meantime, the line stays
        if not await db.run("delete from match_queue where kind = %(k)s and item_id = %(i)s and version = %(v)s", k=q["kind"], i=q["item_id"], v=q["version"]):
            await db.run("update match_queue set free_at = now() where kind = %(k)s and item_id = %(i)s and free_at < 'infinity'", k=q["kind"], i=q["item_id"])
    return True


async def sweep() -> int:
    """Everything is read again once a day, because papers and dates end without anybody changing a record. In small parts, so the queue stays short."""
    async with transaction() as db:
        if not await db.val(ON):
            return 0
        n = 0
        for kind, table in (("need", "match_needs"), ("offer", "match_offers")):
            n += await db.run(f"insert into match_queue (kind, item_id) select %(k)s, id from (select id from {table} where read_at < now() - interval '1 day' order by read_at limit 2000) x order by id on conflict do nothing", k=kind)  # noqa: S608 - names come from code
        return n


async def stuck() -> int:
    """How many changes could not be read at all. Shown under System health."""
    async with transaction() as db:
        n = int(await db.val("select count(*) from match_queue where tries >= 8"))
    if n:
        raise RuntimeError(f"{n} changes could not be read. See the log of the match worker.")
    return 0

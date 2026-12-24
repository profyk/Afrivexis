"""The help desk: a chat on the website, the merchant portal and the app for members and visitors, and one shared desk for staff.

Every question is a ticket with a number. Each team sees only its own kind of question: billing for the money team, privacy for the
privacy team, everything else for support. An office sees the questions from its own countries.
"""
import re
import secrets
from datetime import UTC, datetime, time, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Header
from pydantic import EmailStr, Field, StringConstraints, field_validator

from .. import mail
from ..config import settings
from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify
from .admin import mask
from .common import In, Page, Reason, Short, Size, Text

router = APIRouter(prefix="/support", tags=["help chat"])
desk = APIRouter(prefix="/desk/support", tags=["help desk"])
CATEGORIES = {"account": "My account and sign-in", "listing": "A tender, grant or other notice", "merchant": "Posting and my merchant page", "company_check": "Company checks", "billing": "Plans and payment", "safety": "A scam or something unsafe",
              "technical": "Something does not work", "privacy": "My personal information", "other": "Something else"}
Category = Literal["account", "listing", "merchant", "company_check", "billing", "safety", "technical", "privacy", "other"]
Key = Annotated[str | None, Header(alias="x-support-key", max_length=100)]
DESK = ("tickets.handle", "tickets.billing", "compliance.manage")


# ---------- Opening hours ----------
async def rules(db: Db) -> dict[str, Any]:
    async with db.system():
        return await db.val("select value from system_settings where key = 'help_desk'")


def is_open(r: dict[str, Any], now: datetime | None = None) -> bool:
    t = (now or datetime.now(UTC)).astimezone(ZoneInfo(r["timezone"]))
    return t.isoweekday() in r["days"] and time.fromisoformat(r["opens"]) <= t.time() < time.fromisoformat(r["closes"])


def due(r: dict[str, Any], hours: float, now: datetime | None = None) -> datetime:
    """Counts working hours only, so a question sent on Friday evening is not late on Saturday."""
    zone = ZoneInfo(r["timezone"])
    t, left = (now or datetime.now(UTC)).astimezone(zone), timedelta(hours=hours)
    for _ in range(60):
        start, end = (datetime.combine(t.date(), time.fromisoformat(r[k]), zone) for k in ("opens", "closes"))
        if t.isoweekday() in r["days"] and t < end:
            t = max(t, start)
            if t + left <= end:
                return (t + left).astimezone(UTC)
            left -= end - t
        t = datetime.combine(t.date() + timedelta(days=1), time(0), zone)
    return t.astimezone(UTC)


# ---------- The member's or visitor's side ----------
@router.get("/info")
async def info(ctx: Public):
    r = await rules(ctx.db)
    unread = await ctx.db.val("select count(*) from support_tickets where user_id = %(u)s and last_staff_at > customer_read_at", u=ctx.maybe_user["id"]) if ctx.maybe_user else 0
    return {"team": r["team_name"], "welcome": r["welcome"], "away": r["away"], "open": is_open(r), "hours": {k: r[k] for k in ("days", "opens", "closes", "timezone")}, "categories": [{"value": k, "label": v} for k, v in CATEGORIES.items()], "unread": unread}


class AskIn(In):
    category: Category
    message: Text
    subject: Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None = None
    name: Short | None = None
    email: EmailStr | None = None
    organisation_id: UUID | None = None
    place: Literal["site", "portal", "app"] = "site"
    website: str = ""  # hidden from people; only automated senders fill it in


async def open_ticket(ctx: Ctx, *, category: str, message: str, subject: str | None, name: str, email: str, org: UUID | None = None, place: str = "site", channel: str = "chat") -> dict[str, Any]:
    r = await rules(ctx.db)
    uid = ctx.maybe_user["id"] if ctx.maybe_user else None
    key = None if uid else secrets.token_urlsafe(32)
    priority = "high" if category == "safety" else "normal"
    async with ctx.db.system() as db:
        country = await db.val("select coalesce(app.org_country(%(o)s), app.user_country(%(u)s))", o=org, u=uid)
        # The smallest open office that covers the country, so a country office comes before its region.
        office = await db.val("select id from offices where status = 'open' and kind <> 'head_office' and %(c)s = any(covers) order by kind = 'country' desc, cardinality(covers) limit 1", c=country) if country else None
        t = await db.insert("support_tickets", "id, ref, subject, first_reply_due", user_id=uid, name=name, email=email, organisation_id=org, category=category, subject=" ".join((subject or message).split())[:120], priority=priority, place=place, channel=channel,
                            country_code=country, office_id=office, guest_keys=[mail.key_hash(key)] if key else [], first_reply_due=due(r, r["reply_hours"][priority]))
        await db.insert("support_messages", ticket_id=t["id"], side="member", author_id=uid, body=message)
    when = "We are open now." if is_open(r) else f"Our team is back at {r['opens']} on the next working day."
    await mail.send_template(ctx.db, "ticket_received", email, {"name": name, "ref": t["ref"], "subject": t["subject"], "when": when}, link=f"/support/{t['id']}" + (f"#key={key}" if key else ""), user_id=uid, stream="support")
    return {"id": t["id"], "ref": t["ref"], "key": key, "reply_by": t["first_reply_due"]}


@router.post("/tickets", status_code=201)
async def ask(body: AskIn, ctx: Public):
    await ctx.limit("support_ask", 10 if ctx.maybe_user else 4, 3600)
    if body.website:
        return {"id": None, "ref": "H-00000000", "key": None, "reply_by": None}
    u = ctx.maybe_user
    if not u and not (body.name and body.email):
        raise invalid("email", "Add your name and email, so that we can answer you.")
    if body.organisation_id and not (u and await ctx.db.val("select app.is_member(%(o)s)", o=body.organisation_id)):
        raise not_found("This organisation")
    return await open_ticket(ctx, category=body.category, message=body.message, subject=body.subject, name=u["display_name"] if u else str(body.name), email=u["email"] if u else str(body.email), org=body.organisation_id, place=body.place)


@router.get("/tickets")
async def mine(ctx: User, page: Page = 1, size: Size = 20):
    return await ctx.db.page("select id, ref, category, subject, status, created_at, updated_at, last_staff_at > customer_read_at as unread, count(*) over() as total_ from support_tickets where user_id = %(u)s order by updated_at desc", page, size, u=ctx.uid)


async def _mine(ctx: Ctx, tid: UUID, key: str | None) -> dict[str, Any]:
    """The member who asked, or the visitor who holds the key from the chat or the email."""
    async with ctx.db.system() as db:
        t = await db.one("select * from support_tickets where id = %(t)s", t=tid)
    if t and ((ctx.maybe_user and t["user_id"] == ctx.maybe_user["id"]) or (key and not t["user_id"] and mail.key_hash(key) in t["guest_keys"])):
        return t
    raise not_found("This conversation")


@router.get("/tickets/{tid}")
async def conversation(tid: UUID, ctx: Public, x_support_key: Key = None, after: int = 0):
    t = await _mine(ctx, tid, x_support_key)
    async with ctx.db.system() as db:
        rows = await db.all("select m.id, m.side, m.body, m.created_at, case when m.side = 'staff' then split_part(u.display_name, ' ', 1) end as agent from support_messages m left join users u on u.id = m.author_id where m.ticket_id = %(t)s and not m.internal and m.id > %(a)s order by m.id limit 500", t=tid, a=after)
        if t["last_staff_at"] and t["last_staff_at"] > t["customer_read_at"]:
            await db.run("update support_tickets set customer_read_at = now() where id = %(t)s", t=tid)
    r = await rules(ctx.db)
    return {**{k: t[k] for k in ("id", "ref", "category", "subject", "status", "created_at", "rating", "first_reply_due")}, "waiting_for_us": t["first_replied_at"] is None, "team": r["team_name"], "open_now": is_open(r), "away": r["away"], "messages": rows}


class SayIn(In):
    body: Text


@router.post("/tickets/{tid}/messages", status_code=201)
async def say(tid: UUID, body: SayIn, ctx: Public, x_support_key: Key = None):
    t = await _mine(ctx, tid, x_support_key)
    await ctx.limit(f"support_say:{tid}", 40, 600)
    if t["status"] == "closed":
        raise conflict("closed", "This conversation is closed. Please start a new one.")
    async with ctx.db.system() as db:
        m = await db.insert("support_messages", "id, created_at", ticket_id=tid, side="member", author_id=t["user_id"], body=body.body)
        await db.run("update support_tickets set status = 'open', solved_at = null, last_customer_at = now(), customer_read_at = now() where id = %(t)s", t=tid)
    if t["assigned_to"] and t["status"] != "open":
        await notify(ctx.db, t["assigned_to"], "team", f"New answer from the member ({t['ref']})", t["subject"], f"/admin/support/{tid}", email=False)
    return m


class RateIn(In):
    rating: Annotated[int, Field(ge=1, le=5)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)] | None = None


@router.post("/tickets/{tid}/rate")
async def rate(tid: UUID, body: RateIn, ctx: Public, x_support_key: Key = None):
    t = await _mine(ctx, tid, x_support_key)
    if t["status"] not in ("solved", "closed"):
        raise conflict("not_solved", "Tell us how we did once your question is solved.")
    async with ctx.db.system() as db:
        await db.update("support_tickets", {"id": tid}, {"rating": body.rating, "rating_note": body.note}, "id")
    return {"ok": True}


@router.post("/tickets/{tid}/solved")
async def solved_by_member(tid: UUID, ctx: Public, x_support_key: Key = None):
    t = await _mine(ctx, tid, x_support_key)
    if t["status"] not in ("open", "waiting"):
        raise conflict("closed", "This conversation is finished already.")
    async with ctx.db.system() as db:
        await db.run("update support_tickets set status = 'solved', solved_at = now() where id = %(t)s", t=tid)
    return {"ok": True}


# ---------- The staff desk ----------
@desk.get("")
async def queue(ctx: User, view: Literal["mine", "unassigned", "open", "waiting", "late", "solved"] = "open", category: Category | None = None, country: str | None = None, q: str | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff(*DESK)
    # Row-level security leaves out every question outside the person's own team and region, also in the counts.
    where = {"mine": "t.assigned_to = app.uid() and t.status in ('open','waiting')", "unassigned": "t.assigned_to is null and t.status = 'open'", "open": "t.status = 'open'", "waiting": "t.status = 'waiting'",
             "late": "t.status = 'open' and t.first_replied_at is null and t.first_reply_due < now()", "solved": "t.status in ('solved','closed')"}
    scope = "app.staff_ticket(t.category, t.country_code, t.office_id)"  # a staff member's own question to support is not on the desk
    data = await ctx.db.page(f"""select t.id, t.ref, t.name, t.category, t.subject, t.status, t.priority, t.country_code, t.place, t.first_reply_due, t.first_replied_at, t.last_customer_at, t.last_staff_at, t.created_at, t.updated_at, t.rating, t.assigned_to, t.assigned_to = app.uid() as mine, a.display_name as assignee, o.name as office,
        (select left(m.body, 140) from support_messages m where m.ticket_id = t.id and m.side = 'member' order by m.id desc limit 1) as last_words, count(*) over() as total_ from support_tickets t left join people a on a.id = t.assigned_to left join offices o on o.id = t.office_id
        where {scope} and {where[view]} and (%(c)s::text is null or t.category = %(c)s) and (%(k)s::text is null or t.country_code = %(k)s) and (%(q)s::text is null or t.ref = upper(%(q)s) or t.subject ilike '%%' || %(q)s || '%%' or t.name ilike '%%' || %(q)s || '%%')
        order by {"t.updated_at desc" if view == "solved" else "array_position(array['urgent','high','normal','low'], t.priority), coalesce(t.first_replied_at, t.first_reply_due), t.id"}""", page, size, c=category, k=country, q=q or None)  # noqa: S608
    counts = await ctx.db.one("select " + ", ".join(f"count(*) filter (where {w}) as {v}" for v, w in where.items() if v != "solved") + f" from support_tickets t where {scope} and t.status in ('open','waiting')")  # noqa: S608
    return data | {"counts": counts, "open_now": is_open(await rules(ctx.db)), "can_manage": await ctx.staff_can("tickets.manage"), "categories": CATEGORIES}


async def _ticket(ctx: Ctx, tid: UUID) -> dict[str, Any]:
    await ctx.require_staff(*DESK)
    t = await ctx.db.one("select * from support_tickets t where id = %(t)s and app.staff_ticket(t.category, t.country_code, t.office_id)", t=tid)
    if not t:
        raise not_found("This question")
    if t["user_id"] == ctx.uid:
        raise forbidden("Someone else must answer your own question.")
    return t


@desk.get("/replies")
async def replies(ctx: User):
    await ctx.require_staff("tickets.handle", "tickets.billing", "tickets.manage")
    return await ctx.db.all("select id, title, body, category, updated_at from support_replies order by title")


class SavedIn(In):
    title: Short
    body: Text
    category: Category | None = None


@desk.post("/replies", status_code=201)
async def add_reply(body: SavedIn, ctx: User):
    await ctx.require_staff("tickets.manage")
    row = await ctx.db.insert("support_replies", created_by=ctx.uid, **body.model_dump())
    await ctx.audit("support.reply_saved", target=("support_reply", row["id"]))
    return row


@desk.put("/replies/{rid}")
async def edit_reply(rid: UUID, body: SavedIn, ctx: User):
    await ctx.require_staff("tickets.manage")
    if not await ctx.db.update("support_replies", {"id": rid}, body.model_dump(), "id"):
        raise not_found("This saved reply")
    await ctx.audit("support.reply_saved", target=("support_reply", rid))
    return {"ok": True}


@desk.delete("/replies/{rid}")
async def drop_reply(rid: UUID, ctx: User):
    await ctx.require_staff("tickets.manage")
    if not await ctx.db.run("delete from support_replies where id = %(r)s", r=rid):
        raise not_found("This saved reply")
    await ctx.audit("support.reply_removed", target=("support_reply", rid))
    return {"ok": True}


class Hours(In):
    urgent: Annotated[int, Field(ge=1, le=80)]
    high: Annotated[int, Field(ge=1, le=80)]
    normal: Annotated[int, Field(ge=1, le=80)]
    low: Annotated[int, Field(ge=1, le=80)]


class DeskRules(In):
    timezone: Short
    days: Annotated[list[Annotated[int, Field(ge=1, le=7)]], Field(min_length=1, max_length=7)]
    opens: Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
    closes: Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
    reply_hours: Hours
    team_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    welcome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
    away: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception as e:
            raise ValueError("Use a time zone such as Africa/Johannesburg.") from e
        return v


@desk.get("/settings")
async def desk_settings(ctx: User):
    await ctx.require_staff("tickets.manage")
    return await rules(ctx.db)


@desk.put("/settings")
async def set_desk(body: DeskRules, ctx: User):
    await ctx.require_staff("tickets.manage")
    if body.opens >= body.closes:
        raise invalid("closes", "The desk must close after it opens.")
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s, updated_by = %(u)s, updated_at = now() where key = 'help_desk'", v=body.model_dump() | {"days": sorted(set(body.days))}, u=ctx.uid)
    await ctx.audit("support.settings", target=("setting", "help_desk"), changes=body.model_dump())
    return {"ok": True}


@desk.get("/results")
async def results(ctx: User, days: Annotated[int, Field(ge=7, le=365)] = 30):
    """How the desk is doing. People are listed so work can be shared fairly, not to rank them in public."""
    await ctx.require_staff("tickets.manage")
    numbers = """count(*) as asked, count(*) filter (where t.status in ('solved','closed')) as solved, count(t.first_replied_at) as answered, count(*) filter (where t.first_replied_at <= t.first_reply_due) as on_time,
        round((extract(epoch from percentile_cont(0.5) within group (order by t.first_replied_at - t.created_at)) / 60)::numeric)::int as middle_minutes, round(avg(t.rating), 1)::float as rating, count(t.rating) as ratings"""
    scope = "from support_tickets t left join people p on p.id = t.assigned_to left join offices o on o.id = t.office_id where t.created_at > now() - make_interval(days => %(d)s) and app.staff_ticket(t.category, t.country_code, t.office_id)"
    return {"total": await ctx.db.one(f"select {numbers} {scope}", d=days), "by_category": [{**r, "name": CATEGORIES[r["name"]]} for r in await ctx.db.all(f"select t.category as name, {numbers} {scope} group by t.category order by asked desc", d=days)],  # noqa: S608
            "by_office": await ctx.db.all(f"select coalesce(o.name, 'No office yet') as name, {numbers} {scope} group by o.name order by asked desc", d=days), "by_person": await ctx.db.all(f"select p.display_name as name, {numbers} {scope} and t.assigned_to is not null group by p.display_name order by p.display_name", d=days),  # noqa: S608
            "comments": await ctx.db.all(f"select t.id, t.ref, t.rating, t.rating_note {scope} and t.rating_note is not null order by t.updated_at desc limit 20", d=days)}  # noqa: S608


async def _agents(db: Db, category: str, country: str | None, office: UUID | None) -> list[dict[str, Any]]:
    """Colleagues whose own roles let them open this question."""
    return await db.all("""select distinct u.id, u.display_name from staff_roles s join users u on u.id = s.user_id and u.account_kind = 'staff' and u.status = 'active' join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = app.ticket_perm(%(c)s) join permissions x on x.code = rp.permission_code
        left join staff_profiles p on p.user_id = u.id left join offices o on o.id = s.office_id where s.ended_at is null and p.locked_at is null and coalesce(p.status, 'active') = 'active'
        and (s.office_id is null or (x.regional and o.status = 'open' and (%(k)s = any(o.covers) or app.office_within(%(o)s, o.id)))) order by u.display_name""", c=category, k=country, o=office)


@desk.get("/{tid}")
async def ticket(tid: UUID, ctx: User):
    t = await _ticket(ctx, tid)
    t.pop("guest_keys")
    t["email"] = mask(t["email"])
    t["messages"] = await ctx.db.all("select m.id, m.side, m.internal, m.body, m.created_at, p.display_name as author from support_messages m left join people p on p.id = m.author_id where m.ticket_id = %(t)s order by m.id", t=tid)
    async with ctx.db.system() as db:
        t["organisation"] = await db.val("select name from organisations where id = %(o)s", o=t["organisation_id"]) if t["organisation_id"] else None
        t["office"] = await db.val("select name from offices where id = %(o)s", o=t["office_id"]) if t["office_id"] else None
        t["assignee"] = await db.val("select display_name from users where id = %(u)s", u=t["assigned_to"]) if t["assigned_to"] else None
        t["agents"] = await _agents(db, t["category"], t["country_code"], t["office_id"])
        t["offices"] = await db.all("select id, name from offices where status = 'open' order by name")
    t["earlier"] = await ctx.db.all("select id, ref, subject, status, created_at from support_tickets t where t.user_id = %(u)s and t.id <> %(t)s and app.staff_ticket(t.category, t.country_code, t.office_id) order by created_at desc limit 10", u=t["user_id"], t=tid) if t["user_id"] else []
    t["can"] = {"see_person": bool(t["user_id"]) and await ctx.staff_can("users.find"), "see_organisation": bool(t["organisation_id"]) and await ctx.staff_can("orgs.find")}
    t["categories"] = CATEGORIES
    return t


class AnswerIn(In):
    body: Text
    internal: bool = False
    then: Literal["waiting", "solved"] = "waiting"


@desk.post("/{tid}/messages", status_code=201)
async def answer(tid: UUID, body: AnswerIn, ctx: User):
    t = await _ticket(ctx, tid)
    if t["status"] == "closed" and not body.internal:
        raise conflict("closed", "This question is closed. The member can start a new one.")
    async with ctx.db.system() as db:
        m = await db.insert("support_messages", ticket_id=tid, side="staff", author_id=ctx.uid, internal=body.internal, body=body.body)
        if not body.internal:
            await db.run("""update support_tickets set status = %(s)s, last_staff_at = now(), first_replied_at = coalesce(first_replied_at, now()), assigned_to = coalesce(assigned_to, %(u)s), solved_at = case when %(s)s = 'solved' then now() end where id = %(t)s""", s=body.then, u=ctx.uid, t=tid)
    if not body.internal and body.then == "solved":
        await mail.send_template(ctx.db, "ticket_solved", t["email"], t, link=await mail.ticket_link(ctx.db, t), user_id=t["user_id"], stream="support")
    if not body.internal and t["user_id"]:
        await notify(ctx.db, t["user_id"], "support", f"New answer to your question ({t['ref']})", t["subject"], f"/support/{tid}", email=False)
    await ctx.audit("support.noted" if body.internal else "support.answered", org=None if body.internal else t["organisation_id"], target=("support_ticket", tid))
    return m


class TicketIn(In):
    status: Literal["open", "waiting", "solved", "closed"] | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None
    category: Category | None = None
    office_id: UUID | None = None
    assigned_to: UUID | None = None
    note: Reason | None = None  # for the colleague who takes over


@desk.post("/{tid}")
async def change(tid: UUID, body: TicketIn, ctx: User):
    t = await _ticket(ctx, tid)
    vals = body.given("note")
    for k in ("status", "priority", "category"):
        if k in vals and vals[k] is None:
            vals.pop(k)
    if "priority" in vals and not t["first_replied_at"]:
        r = await rules(ctx.db)
        vals["first_reply_due"] = due(r, r["reply_hours"][vals["priority"]], t["created_at"])
    if vals.get("status") == "solved":
        vals["solved_at"] = datetime.now(UTC)
    new = t | vals
    async with ctx.db.system() as db:
        if vals.get("office_id") and not await db.val("select 1 from offices where id = %(o)s and status = 'open'", o=vals["office_id"]):
            raise invalid("office_id", "Choose an open office.")
        able = {a["id"] for a in await _agents(db, new["category"], new["country_code"], new["office_id"])}
        if vals.get("assigned_to") and vals["assigned_to"] not in able:
            raise invalid("assigned_to", "This person’s role doesn’t open this kind of question.")
        if new["assigned_to"] and new["assigned_to"] not in able:  # it moved to another team
            vals["assigned_to"] = None
        await db.update("support_tickets", {"id": tid}, vals, "id")
        if body.note:
            await db.insert("support_messages", ticket_id=tid, side="staff", author_id=ctx.uid, internal=True, body=body.note)
        still_mine = await db.val("select app.staff_ticket(category, country_code, office_id) from support_tickets where id = %(t)s", t=tid)
    if vals.get("assigned_to") and vals["assigned_to"] not in (ctx.uid, t["assigned_to"]):
        await notify(ctx.db, vals["assigned_to"], "team", f"A question was given to you ({t['ref']})", t["subject"], f"/admin/support/{tid}", email=False)
    await ctx.audit("support.changed", org=t["organisation_id"], target=("support_ticket", tid), changes={k: str(v) for k, v in vals.items()}, reason=body.note)
    return {"ok": True, "still_visible": still_mine}


# ---------- Branded email ----------
email_desk = APIRouter(prefix="/desk/email", tags=["email design"])


class BrandIn(In):
    sender_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60, pattern=r"^[\w .&'-]+$")]
    support_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60, pattern=r"^[\w .&'-]+$")]
    reply_to: EmailStr | Literal[""] = ""
    footer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    accent: Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class TemplateIn(In):
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)]
    body: Text
    button: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)] | None = None


EXAMPLE = {"inviter": "Thandi", "name": "Amina", "job": "Support agent", "roles": "Support", "office": "for every office", "message": "This is an example message.", "expires": "31 December 2026", "ref": "H-1A2B3C4D", "subject": "I can’t open the tender",
           "when": "We are open now.", "agent": "Sipho", "team": "Afrivexis Support", "title": "New recovery codes were made", "text": "Your earlier recovery codes no longer work.", "number": "AFX-2026-00012", "what": "Professional plan, one month", "total": "R99.00", "due": "31 December 2026", "date": "28 December 2026", "invoice": "AFX-2026-00012", "reason": "The plan ended early.", "seller": "Example Traders", "until": "7 January 2027", "plan": "Professional", "card": "4081"}


@email_desk.get("")
async def email_overview(ctx: User):
    await ctx.require_staff("email.manage")
    async with ctx.db.system() as db:
        n = await db.one("""select count(*) filter (where status = 'sent') as sent, count(*) filter (where status = 'queued') as queued, count(*) filter (where status = 'failed') as failed, count(*) filter (where status = 'suppressed') as stopped,
            count(*) filter (where events @> '["email.delivered"]') as delivered, count(*) filter (where events @> '["email.bounced"]') as bounced from email_outbox where created_at > now() - interval '30 days'""")
    s = settings()
    return {"brand": await mail.brand(ctx.db), "templates": await ctx.db.all("select * from email_templates order by name"), "numbers": n, "connected": bool(s.resend_api_key), "from": mail.sender({}, await mail.brand(ctx.db))}


@email_desk.put("/brand")
async def set_brand(body: BrandIn, ctx: User):
    await ctx.require_staff("email.manage")
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s, updated_by = %(u)s, updated_at = now() where key = 'email_brand'", v=body.model_dump(), u=ctx.uid)
    await ctx.audit("email.brand", target=("setting", "email_brand"), changes=body.model_dump())
    return {"ok": True}


async def _template(ctx: Ctx, key: str, body: TemplateIn) -> dict[str, Any]:
    t = await ctx.db.one("select * from email_templates where key = %(k)s", k=key)
    if not t:
        raise not_found("This email")
    for field in ("subject", "body"):
        if wrong := set(re.findall(r"\{(\w*)\}", getattr(body, field))) - set(t["words"]):
            raise invalid(field, f"{{{sorted(wrong)[0]}}} is not one of the words we can fill in here.")
    return t


@email_desk.put("/templates/{key}")
async def set_template(key: str, body: TemplateIn, ctx: User):
    await ctx.require_staff("email.manage")
    t = await _template(ctx, key, body)
    await ctx.db.update("email_templates", {"key": key}, body.model_dump() | {"updated_by": ctx.uid}, "key")
    await ctx.audit("email.template", target=("email_template", key), changes={"from": {k: t[k] for k in ("subject", "body", "button")}, "to": body.model_dump()})
    return {"ok": True}


class TryIn(TemplateIn):
    key: Short
    brand: BrandIn
    send: bool = False


@email_desk.post("/preview")
async def preview(body: TryIn, ctx: User):
    """Shows the email with example words. With `send`, it also goes to the person's own inbox, and to nobody else."""
    await ctx.require_staff("email.manage")
    await _template(ctx, body.key, body)
    stream = "support" if body.key.startswith("ticket") else "billing" if body.key in ("invoice_issued", "invoice_paid", "credit_note", "payment_failed", "payment_reminder", "plan_renews", "plan_ended", "refund_sent") else "client" if body.key.startswith("client_") else "security"
    words = EXAMPLE | {"team": body.brand.support_name}
    row = {"subject": mail.fill(body.subject, words), "body_text": mail.fill(body.body, words).strip(), "link": None if stream == "client" else settings().web_url, "button": body.button, "stream": stream, "from_name": "Example Traders" if stream == "client" else None, "template": body.key}
    if body.send:
        await ctx.limit("email_test", 10, 3600)
        async with ctx.db.system() as db:
            await db.insert("email_outbox", user_id=ctx.uid, to_email=ctx.user["email"], category="account", **{**row, "subject": f"[Test] {row['subject']}"})
        await ctx.audit("email.test_sent", target=("email_template", body.key))
    return {"html": mail.render(row, body.brand.model_dump()), "from": mail.sender(row, body.brand.model_dump()), "subject": row["subject"], "sent": body.send}


@email_desk.get("/log")
async def log(ctx: User, status: Literal["queued", "sent", "failed", "suppressed"] | None = None, page: Page = 1, size: Size = 30):
    """Whether emails arrived. Addresses are shortened and the text is never shown, because it belongs to the member."""
    await ctx.require_staff("email.manage")
    async with ctx.db.system() as db:
        data = await db.page("select e.id, e.to_email, coalesce(t.name, e.category) as kind, e.status, e.attempts, e.last_error, e.created_at, e.sent_at, e.events, count(*) over() as total_ from email_outbox e left join email_templates t on t.key = e.template where (%(s)s::text is null or e.status = %(s)s) order by e.created_at desc", page, size, s=status)
    for r in data["items"]:
        r["to_email"] = mask(r["to_email"])
    return data


@email_desk.post("/log/{eid}/retry")
async def retry(eid: UUID, ctx: User):
    await ctx.require_staff("email.manage")
    async with ctx.db.system() as db:
        if not await db.run("update email_outbox set status = 'queued', attempts = 0, next_attempt_at = now(), last_error = null where id = %(i)s and status = 'failed'", i=eid):
            raise conflict("not_failed", "Only an email that failed can be sent again.")
    await ctx.audit("email.retried", target=("email", eid))
    return {"ok": True}

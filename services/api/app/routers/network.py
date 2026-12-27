"""Connections, introductions, messages, groups and events."""
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify, notify_org
from ..scam import note, warnings
from .common import In, Page, Short, Size, Text, Url

router = APIRouter(tags=["network"])


# ---------- Organisation connections and introductions ----------
class ConnectIn(In):
    from_org: UUID
    to_org: UUID
    kind: Literal["connection", "introduction"] = "connection"
    purpose: Text
    opportunity_id: UUID | None = None
    video: UUID | None = None  # the last video of this company that the person played before writing


@router.get("/organisations/{org}/connections")
async def connections(org: UUID, ctx: User):
    await ctx.require(org, "network.request")
    rows = await ctx.db.all("select * from connections where %(o)s in (from_org, to_org) order by created_at desc limit 500", o=org)
    async with ctx.db.system() as db:
        info = {r["id"]: r for r in await db.all("select o.id, o.name, o.country_code, o.verification_level, c.slug, c.published from organisations o join company_profiles c on c.organisation_id = o.id where o.id = any(%(i)s)", i=list({x for r in rows for x in (r["from_org"], r["to_org"])}))}
    for r in rows:
        r["incoming"] = r["to_org"] == org
        r["other"] = info[r["from_org"] if r["incoming"] else r["to_org"]]
    return rows


@router.post("/connections", status_code=201)
async def connect(body: ConnectIn, ctx: User):
    return await ask(ctx, body)


async def ask(ctx: Ctx, body: ConnectIn, *, other: dict[str, Any] | None = None, match: UUID | None = None) -> dict[str, Any]:
    """`other` is given for a match, because a business with a need may have no public page."""
    await ctx.require(body.from_org, "network.request")
    await ctx.limit("connect", 30, 86400)
    if body.from_org == body.to_org:
        raise invalid("to_org", "Choose another organisation.")
    async with ctx.db.system() as db:
        me = await db.one("select name, kind, country_code, verification_level, international from organisations where id = %(o)s", o=body.from_org)
        assert me
        if me["international"]:
            raise forbidden("Buyers write to you first. You can answer everyone who asks about your products.")
        other = other or await db.one("select id, name, country_code, international from public_companies where id = %(o)s", o=body.to_org)
        if not other:
            raise not_found("This company")
        # Sellers from outside Africa joined to be asked, so every buyer may write to them from their own page.
        if me["country_code"] != other["country_code"] and not other.get("international") and me["verification_level"] < (2 if me["kind"] == "registered" else 1):
            raise forbidden("Get your business checked before you write first to another country. It is free, under Verification. You can still answer businesses that write to you.")
        if await db.val("select 1 from organisation_blocks where (organisation_id, blocked_org) in ((%(a)s, %(b)s), (%(b)s, %(a)s))", a=body.from_org, b=body.to_org):
            raise conflict("not_reachable", "You can’t send this business a request.")
        if body.kind == "connection" and await db.val("select 1 from connections where least(from_org,to_org) = least(%(a)s,%(b)s) and greatest(from_org,to_org) = greatest(%(a)s,%(b)s) and kind = 'connection' and status in ('pending','accepted')", a=body.from_org, b=body.to_org):
            raise conflict("already_connected", "You are already connected or have an open request.")
        if await db.val("select count(*) from connections where from_org = %(a)s and to_org = %(b)s and created_at > now() - interval '30 days'", a=body.from_org, b=body.to_org) >= 3:
            raise conflict("too_many_requests", "You have contacted this company several times this month. Please wait for an answer.")
    row = await ctx.db.insert("connections", requested_by=ctx.uid, match_id=match, **body.model_dump(exclude={"video"}))
    if body.video:
        async with ctx.db.system() as db:
            await db.run("update media set enquiries = enquiries + 1 where id = %(m)s and organisation_id = %(o)s and kind = 'video' and status = 'shown'", m=body.video, o=body.to_org)
    await ctx.audit("connection.requested", org=body.from_org, target=("connection", row["id"]), changes={"to": body.to_org, "kind": body.kind})
    await notify_org(ctx.db, body.to_org, "network.request", "connections", f"{me['name']} sent {'an introduction' if body.kind == 'introduction' else 'a connection'} request", body.purpose, f"/orgs/{body.to_org}/connections")
    return row


class AnswerIn(In):
    answer: Literal["accepted", "declined", "withdrawn"]


async def _start_conversation(db: Any, subject: str | None, parties: list[tuple[str, UUID]]) -> UUID:
    c = await db.insert("conversations", subject=subject)
    for kind, pid in parties:
        await db.insert("conversation_parties", conversation_id=c["id"], **{kind: pid})
    return c["id"]


@router.post("/connections/{cid}/answer")
async def answer(cid: UUID, body: AnswerIn, ctx: User):
    c = await ctx.db.one("select * from connections where id = %(c)s", c=cid)
    if not c:
        raise not_found("This request")
    if c["status"] != "pending":
        raise conflict("answered", "This request was already answered.")
    side = c["from_org"] if body.answer == "withdrawn" else c["to_org"]
    if not await ctx.can(side, "network.request"):
        raise forbidden("Only the other side can answer this request.")
    conv = None
    async with ctx.db.system() as db:
        await db.run("update connections set status = %(s)s, decided_by = %(u)s, decided_at = now() where id = %(c)s", s=body.answer, u=ctx.uid, c=cid)
        if body.answer == "accepted":
            conv = await db.val("select a.conversation_id from conversation_parties a join conversation_parties b using (conversation_id) where a.organisation_id = %(a)s and b.organisation_id = %(b)s limit 1", a=c["from_org"], b=c["to_org"]) or await _start_conversation(db, None, [("organisation_id", c["from_org"]), ("organisation_id", c["to_org"])])
        name = await db.val("select name from organisations where id = %(o)s", o=c["to_org"])
    await ctx.audit(f"connection.{body.answer}", org=side, target=("connection", cid))
    if body.answer == "accepted":
        await notify_org(ctx.db, c["from_org"], "network.request", "connections", f"{name} accepted your request", "You can now message each other.", f"/messages/{conv}")
    return {"ok": True, "conversation_id": conv}


class OutcomeIn(In):
    outcome: Literal["no_result", "in_discussion", "agreement_reported", "order_reported"]
    note: str | None = None


@router.post("/connections/{cid}/outcome")
async def outcome(cid: UUID, body: OutcomeIn, ctx: User):
    c = await ctx.db.one("select * from connections where id = %(c)s and status = 'accepted'", c=cid)
    if not c:
        raise not_found("This connection")
    side = c["from_org"] if await ctx.can(c["from_org"], "network.request") else c["to_org"]
    async with ctx.db.system() as db:
        await db.run("update connections set outcome = %(o)s, outcome_note = %(n)s where id = %(c)s", o=body.outcome, n=body.note, c=cid)
    await ctx.audit("connection.outcome", org=side, target=("connection", cid), changes={"outcome": body.outcome})
    return {"ok": True}


# ---------- People ----------
@router.get("/people")
async def people(ctx: User, q: str | None = None, skill: str | None = None, page: Page = 1, size: Size = 20):
    """Only people who chose to be listed."""
    async with ctx.db.system() as db:
        return await db.page(
            """select u.id, u.display_name, p.headline, p.country_code, p.labels, coalesce(s.skills, '{}') as skills, count(*) over() as total_ from users u join user_profiles p on p.user_id = u.id
               left join skills_profiles s on s.user_id = u.id and s.visibility = 'members' where u.status = 'active' and u.account_kind = 'customer' and p.is_public and u.id <> %(u)s
               and not exists (select 1 from blocks b where (b.user_id = u.id and b.blocked_user = %(u)s) or (b.user_id = %(u)s and b.blocked_user = u.id))
               and (%(q)s::text is null or u.display_name ilike '%%' || %(q)s || '%%' or p.headline ilike '%%' || %(q)s || '%%') and (%(s)s::text is null or exists (select 1 from unnest(s.skills) k where k ilike '%%' || %(s)s || '%%'))
               order by u.display_name""", page, size, u=ctx.uid, q=q, s=skill)


@router.get("/people/{pid}")
async def person(pid: UUID, ctx: User):
    async with ctx.db.system() as db:
        p = await db.one("select u.id, u.display_name, p.headline, p.bio, p.country_code, p.languages, p.labels, p.is_public from users u join user_profiles p on p.user_id = u.id where u.id = %(p)s and u.status = 'active' and (p.is_public or u.id = %(u)s)", p=pid, u=ctx.uid)
    if not p:
        raise not_found("This person")
    p["skills"] = await ctx.db.one("select headline, summary, skills, work_types from skills_profiles where user_id = %(p)s", p=pid)
    p["entries"] = await ctx.db.all("select kind, title, organisation, started_on, ended_on, description, url, verification_status from skills_entries where user_id = %(p)s order by kind, started_on desc nulls last", p=pid)
    p["connection"] = await ctx.db.one("select id, status, from_user = %(u)s as sent_by_me from person_connections where %(u)s in (from_user,to_user) and %(p)s in (from_user,to_user) and status in ('pending','accepted') limit 1", u=ctx.uid, p=pid)
    return p


class PersonConnect(In):
    to_user: UUID
    message: str | None = None


@router.get("/people-connections")
async def person_connections(ctx: User):
    return await ctx.db.all("select c.id, c.status, c.message, c.created_at, c.to_user = %(u)s as incoming, p.id as person_id, p.display_name, p.headline from person_connections c join people p on p.id = case when c.from_user = %(u)s then c.to_user else c.from_user end where %(u)s in (from_user,to_user) and c.status in ('pending','accepted') order by c.created_at desc", u=ctx.uid)


@router.post("/people-connections", status_code=201)
async def connect_person(body: PersonConnect, ctx: User):
    await ctx.limit("connect", 30, 86400)
    async with ctx.db.system() as db:
        ok = await db.val("""select 1 from users u join user_profiles p on p.user_id = u.id where u.id = %(p)s and u.status = 'active' and p.is_public and u.id <> %(u)s
            and not exists (select 1 from blocks b where b.user_id = u.id and b.blocked_user = %(u)s)""", p=body.to_user, u=ctx.uid)
        if not ok:
            raise not_found("This person")
        if await db.val("select 1 from person_connections where least(from_user,to_user) = least(%(a)s,%(b)s) and greatest(from_user,to_user) = greatest(%(a)s,%(b)s) and (status in ('pending','accepted') or (status = 'declined' and created_at > now() - interval '30 days'))", a=ctx.uid, b=body.to_user):
            raise conflict("already_connected", "There is already a request between you.")
    row = await ctx.db.insert("person_connections", from_user=ctx.uid, to_user=body.to_user, message=(body.message or "")[:1000] or None)
    await notify(ctx.db, body.to_user, "connections", f"{ctx.user['display_name']} wants to connect", body.message or "", "/people")
    return row


@router.post("/people-connections/{cid}/answer")
async def answer_person(cid: UUID, body: AnswerIn, ctx: User):
    c = await ctx.db.one("select * from person_connections where id = %(c)s and status = 'pending'", c=cid)
    if not c or ctx.uid != (c["from_user"] if body.answer == "withdrawn" else c["to_user"]):
        raise not_found("This request")
    conv = None
    async with ctx.db.system() as db:
        await db.run("update person_connections set status = %(s)s, decided_at = now() where id = %(c)s", s=body.answer, c=cid)
        if body.answer == "accepted":
            conv = await _start_conversation(db, None, [("user_id", c["from_user"]), ("user_id", c["to_user"])])
    if body.answer == "accepted":
        await notify(ctx.db, c["from_user"], "connections", f"{ctx.user['display_name']} accepted your request", link=f"/messages/{conv}")
    return {"ok": True, "conversation_id": conv}


@router.put("/people/{pid}/block")
async def block(pid: UUID, ctx: User):
    if pid == ctx.uid:
        raise invalid("person", "You cannot block yourself.")
    await ctx.db.run("insert into blocks (user_id, blocked_user) select %(u)s, id from people where id = %(p)s on conflict do nothing", u=ctx.uid, p=pid)
    async with ctx.db.system() as db:
        await db.run("update person_connections set status = 'withdrawn' where %(u)s in (from_user,to_user) and %(p)s in (from_user,to_user) and status in ('pending','accepted')", u=ctx.uid, p=pid)
    return {"ok": True}


@router.delete("/people/{pid}/block")
async def unblock(pid: UUID, ctx: User):
    await ctx.db.run("delete from blocks where user_id = %(u)s and blocked_user = %(p)s", u=ctx.uid, p=pid)
    return {"ok": True}


# ---------- Messages ----------
async def _names(ctx: Ctx, cid: UUID) -> list[dict[str, Any]]:
    async with ctx.db.system() as db:
        return await db.all("select p.user_id, p.organisation_id, coalesce(o.name, u.display_name) as name from conversation_parties p left join organisations o on o.id = p.organisation_id left join users u on u.id = p.user_id where p.conversation_id = %(c)s", c=cid)


@router.get("/conversations")
async def conversations(ctx: User, page: Page = 1, size: Size = 30):
    await ctx.feature("messaging")
    data = await ctx.db.page(
        """select c.id, c.subject, c.last_message_at, m.body as last_message, m.sender_id = %(u)s as last_mine, m.removed_at,
             (select count(*) from messages x where x.conversation_id = c.id and x.sender_id <> %(u)s and x.created_at > coalesce(r.read_at, 'epoch')) as unread, count(*) over() as total_
           from conversations c left join lateral (select body, sender_id, removed_at from messages where conversation_id = c.id order by created_at desc limit 1) m on true
           left join conversation_reads r on r.conversation_id = c.id and r.user_id = %(u)s order by c.last_message_at desc""", page, size, u=ctx.uid)
    for c in data["items"]:
        c["parties"] = await _names(ctx, c["id"])
        if c.pop("removed_at"):
            c["last_message"] = "Message removed"
    return data


@router.get("/conversations/{cid}")
async def conversation(cid: UUID, ctx: User, before: datetime | None = None):
    c = await ctx.db.one("select id, subject from conversations where id = %(c)s", c=cid)
    if not c:
        raise not_found("This conversation")
    rows = await ctx.db.all("select id, sender_id, sender_org, case when removed_at is null then body else 'Message removed' end as body, created_at from messages where conversation_id = %(c)s and (%(b)s::timestamptz is null or created_at < %(b)s) order by created_at desc limit 50", c=cid, b=before)
    async with ctx.db.system() as db:
        names = {r["id"]: r["display_name"] for r in await db.all("select id, display_name from users where id = any(%(i)s)", i=[r["sender_id"] for r in rows])}
    for r in rows:
        r["warnings"] = [] if r["sender_id"] == ctx.uid else await warnings(ctx.db, r["body"])
        r["sender"], r["mine"] = names.get(r["sender_id"], "Deleted account"), r["sender_id"] == ctx.uid
    await ctx.db.run("insert into conversation_reads values (%(c)s, %(u)s) on conflict (conversation_id, user_id) do update set read_at = now()", c=cid, u=ctx.uid)
    return {**c, "parties": await _names(ctx, cid), "messages": rows[::-1]}


class MessageIn(In):
    body: Text


@router.post("/conversations/{cid}/messages", status_code=201)
async def send(cid: UUID, body: MessageIn, ctx: User):
    await ctx.feature("messaging")
    await ctx.limit("message", 30, 60)
    if not await ctx.db.val("select app.in_conversation(%(c)s)", c=cid):
        raise not_found("This conversation")
    parties = await _names(ctx, cid)
    sender_org = None
    for p in parties:
        if p["organisation_id"] and await ctx.can(p["organisation_id"], "network.request"):
            sender_org = p["organisation_id"]
    async with ctx.db.system() as db:
        others = [p["user_id"] for p in parties if p["user_id"] and p["user_id"] != ctx.uid]
        if others and await db.val("select 1 from blocks where (user_id = any(%(o)s) and blocked_user = %(u)s) or (user_id = %(u)s and blocked_user = any(%(o)s))", o=others, u=ctx.uid):
            raise forbidden("You cannot message this person.")
        orgs = [p["organisation_id"] for p in parties if p["organisation_id"]]
        if len(orgs) == 2 and not await db.val("select 1 from connections where status = 'accepted' and from_org = any(%(o)s) and to_org = any(%(o)s) union all select 1 from investment_interests where conversation_id = %(c)s and status = 'accepted'", o=orgs, c=cid):
            raise forbidden("You need an accepted connection to message this company.")
    row = await ctx.db.insert("messages", "id, created_at", conversation_id=cid, sender_id=ctx.uid, sender_org=sender_org, body=body.body)
    await note(ctx.db, "message", row["id"], [body.body], org=sender_org, user=ctx.uid)
    async with ctx.db.system() as db:
        await db.run("update conversations set last_message_at = now() where id = %(c)s", c=cid)
    stamp = f"msg:{cid}:{row['created_at']:%Y%m%d%H}"  # at most one notice an hour for each conversation
    who = next((p["name"] for p in parties if p["organisation_id"] and p["organisation_id"] == sender_org), ctx.user["display_name"])
    for p in parties:
        if p["user_id"] and p["user_id"] != ctx.uid:
            await notify(ctx.db, p["user_id"], "messages", f"New message from {who}", link=f"/messages/{cid}", dedupe=stamp)
        elif p["organisation_id"] and p["organisation_id"] != sender_org:
            await notify_org(ctx.db, p["organisation_id"], "network.request", "messages", f"New message from {who}", link=f"/messages/{cid}", dedupe=stamp, skip=ctx.uid)
    return row


# ---------- Groups ----------
@router.get("/groups")
async def groups(ctx: Public):
    await ctx.feature("groups")
    async with ctx.db.system() as db:
        return await db.all("select g.id, g.slug, g.name, g.description, g.country_code, (select count(*) from group_members m where m.group_id = g.id) as members, exists (select 1 from group_members m where m.group_id = g.id and m.user_id = %(u)s) as joined from groups g where status = 'active' order by g.name", u=ctx.maybe_user["id"] if ctx.maybe_user else None)


async def _group(ctx: Ctx, slug: str) -> dict[str, Any]:
    g = await ctx.db.one("select id, slug, name, description, country_code from groups where slug = %(s)s and status = 'active'", s=slug)
    if not g:
        raise not_found("This group")
    return g


@router.put("/groups/{slug}/membership")
async def join_group(slug: str, ctx: User):
    g = await _group(ctx, slug)
    await ctx.db.run("insert into group_members values (%(g)s, %(u)s) on conflict do nothing", g=g["id"], u=ctx.uid)
    return {"ok": True}


@router.delete("/groups/{slug}/membership")
async def leave_group(slug: str, ctx: User):
    g = await _group(ctx, slug)
    await ctx.db.run("delete from group_members where group_id = %(g)s and user_id = %(u)s", g=g["id"], u=ctx.uid)
    return {"ok": True}


@router.get("/groups/{slug}")
async def group(slug: str, ctx: User, page: Page = 1, size: Size = 20):
    g = await _group(ctx, slug)
    g["joined"] = bool(await ctx.db.val("select app.in_group(%(g)s)", g=g["id"]))
    posts = await ctx.db.page("""select p.id, p.user_id, coalesce(x.display_name, 'Deleted account') as author, case when p.removed_at is null then p.body else 'Post removed' end as body, p.created_at, count(*) over() as total_ from group_posts p left join people x on x.id = p.user_id
        where p.group_id = %(g)s and p.parent_id is null and not exists (select 1 from blocks b where b.user_id = %(u)s and b.blocked_user = p.user_id) order by p.created_at desc""", page, size, g=g["id"], u=ctx.uid)
    ids = [p["id"] for p in posts["items"]]
    replies = await ctx.db.all("select p.id, p.parent_id, p.user_id, coalesce(x.display_name, 'Deleted account') as author, case when p.removed_at is null then p.body else 'Reply removed' end as body, p.created_at from group_posts p left join people x on x.id = p.user_id where p.parent_id = any(%(i)s) order by p.created_at", i=ids)
    for p in posts["items"]:
        p["replies"] = [r for r in replies if r["parent_id"] == p["id"]]
    return {**g, "posts": posts}


class PostIn(In):
    body: Text
    parent_id: UUID | None = None


@router.post("/groups/{slug}/posts", status_code=201)
async def post(slug: str, body: PostIn, ctx: User):
    await ctx.limit("post", 10, 600)
    g = await _group(ctx, slug)
    if not await ctx.db.val("select app.in_group(%(g)s)", g=g["id"]):
        raise forbidden("Join the group to post.")
    parent = await ctx.db.one("select user_id from group_posts where id = %(p)s and group_id = %(g)s and parent_id is null", p=body.parent_id, g=g["id"]) if body.parent_id else None
    if body.parent_id and not parent:
        raise not_found("This post")
    row = await ctx.db.insert("group_posts", group_id=g["id"], user_id=ctx.uid, body=body.body, parent_id=body.parent_id)
    if parent and parent["user_id"] != ctx.uid:
        await notify(ctx.db, parent["user_id"], "messages", f"{ctx.user['display_name']} replied in {g['name']}", link=f"/groups/{slug}", email=False)
    return row


# ---------- Events ----------
class EventIn(In):
    organisation_id: UUID | None = None
    title: Short
    kind: Literal["webinar", "workshop", "roundtable", "trade_event", "trade_mission", "matchmaking", "meeting"]
    description: Text
    starts_at: datetime
    ends_at: datetime
    timezone: str = "Africa/Johannesburg"
    country_code: str | None = None
    location: str | None = None
    join_url: Url | None = None
    capacity: int | None = None
    sponsor_name: str | None = None


EVENT = "e.id, e.title, e.kind, e.description, e.starts_at, e.ends_at, e.timezone, e.country_code, e.location, e.capacity, e.sponsor_name, e.status, e.organisation_id"


@router.get("/events")
async def events(ctx: Public, past: bool = False, page: Page = 1, size: Size = 20):
    await ctx.feature("events")
    data = await ctx.db.page(f"select {EVENT}, count(*) over() as total_ from events e where e.status = 'published' and e.ends_at {'<' if past else '>='} now() order by e.starts_at {'desc' if past else ''}", page, size)  # noqa: S608
    await _hosts(ctx, data["items"])
    return data


async def _hosts(ctx: Ctx, rows: list[dict[str, Any]]) -> None:
    async with ctx.db.system() as db:
        for r in rows:
            r["host"] = await db.val("select name from organisations where id = %(o)s", o=r["organisation_id"]) if r["organisation_id"] else "Afrivexis"
            r["registered"] = await db.val("select count(*) from event_registrations where event_id = %(e)s and status in ('registered','attended')", e=r["id"])


@router.get("/events/{eid}")
async def event(eid: UUID, ctx: Public):
    e = await ctx.db.one(f"select {EVENT}, e.join_url, e.follow_up from events e where e.id = %(e)s", e=eid)  # noqa: S608
    if not e:
        raise not_found("This event")
    await _hosts(ctx, [e])
    e["mine"] = await ctx.db.val("select status from event_registrations where event_id = %(e)s and user_id = %(u)s", e=eid, u=ctx.uid) if ctx.maybe_user else None
    e["is_host"] = bool(await ctx.db.val("select app.event_host(%(e)s)", e=eid)) if ctx.maybe_user else False
    if e["mine"] not in ("registered", "attended") and not e["is_host"]:
        e["join_url"] = None
    return e


@router.post("/events", status_code=201)
async def add_event(body: EventIn, ctx: User):
    if body.organisation_id:
        await ctx.require(body.organisation_id, "events.manage")
    else:
        await ctx.require_staff("content.edit")
    if body.starts_at.tzinfo is None or body.ends_at.tzinfo is None:
        raise invalid("starts_at", "Include the time zone.")
    if body.ends_at <= body.starts_at:
        raise invalid("ends_at", "The end must be after the start.")
    row = await ctx.db.insert("events", "id, status", **body.model_dump(), created_by=ctx.uid, status="in_review" if body.organisation_id else "draft")
    await ctx.audit("event.created", org=body.organisation_id, target=("event", row["id"]))
    return row


class EventStatus(In):
    status: Literal["published", "cancelled", "in_review"]


@router.post("/events/{eid}/status")
async def event_status(eid: UUID, body: EventStatus, ctx: User):
    e = await ctx.db.one("select * from events where id = %(e)s", e=eid)
    if not e or not await ctx.db.val("select app.event_host(%(e)s)", e=eid):
        raise not_found("This event")
    if body.status == "published":
        await ctx.require_staff("content.edit")
    await ctx.db.update("events", {"id": eid}, {"status": body.status}, "id")
    await ctx.audit(f"event.{body.status}", org=e["organisation_id"], target=("event", eid))
    if body.status == "cancelled":
        for r in await ctx.db.all("select user_id from event_registrations where event_id = %(e)s and status in ('registered','waitlisted')", e=eid):
            await notify(ctx.db, r["user_id"], "events", f"Cancelled: {e['title']}", link=f"/events/{eid}")
    return {"ok": True}


@router.get("/organisations/{org}/events")
async def org_events(org: UUID, ctx: User):
    await ctx.require(org, "events.manage")
    rows = await ctx.db.all(f"select {EVENT} from events e where e.organisation_id = %(o)s order by e.starts_at desc", o=org)  # noqa: S608
    await _hosts(ctx, rows)
    return rows


@router.put("/events/{eid}/registration")
async def register(eid: UUID, ctx: User):
    async with ctx.db.system() as db:
        e = await db.one("select * from events where id = %(e)s and status = 'published' and ends_at > now() and app.org_active(organisation_id) for update", e=eid)
        if not e:
            raise not_found("This event")
        used = await db.val("select count(*) from event_registrations where event_id = %(e)s and status = 'registered' and user_id <> %(u)s", e=eid, u=ctx.uid)
        status = "waitlisted" if e["capacity"] and used >= e["capacity"] else "registered"
        await db.run("insert into event_registrations values (%(e)s, %(u)s, %(s)s) on conflict (event_id, user_id) do update set status = excluded.status where event_registrations.status = 'cancelled'", e=eid, u=ctx.uid, s=status)
        return {"status": await db.val("select status from event_registrations where event_id = %(e)s and user_id = %(u)s", e=eid, u=ctx.uid)}


@router.delete("/events/{eid}/registration")
async def unregister(eid: UUID, ctx: User):
    async with ctx.db.system() as db:
        e = await db.one("select title from events where id = %(e)s for update", e=eid)
        old = await db.val("select status from event_registrations where event_id = %(e)s and user_id = %(u)s", e=eid, u=ctx.uid)
        await db.run("update event_registrations set status = 'cancelled' where event_id = %(e)s and user_id = %(u)s", e=eid, u=ctx.uid)
        nxt = await db.val("update event_registrations set status = 'registered' where (event_id, user_id) = (select event_id, user_id from event_registrations where event_id = %(e)s and status = 'waitlisted' order by created_at limit 1) returning user_id", e=eid) if old == "registered" else None
    if nxt and e:
        await notify(ctx.db, nxt, "events", f"A place opened up: {e['title']}", "You are now registered.", f"/events/{eid}")
    return {"ok": True}


@router.get("/events/{eid}/attendees")
async def attendees(eid: UUID, ctx: User):
    if not await ctx.db.val("select app.event_host(%(e)s)", e=eid):
        raise not_found("This event")
    return await ctx.db.all("select r.user_id, p.display_name, p.headline, r.status, r.created_at from event_registrations r left join people p on p.id = r.user_id where r.event_id = %(e)s order by r.created_at", e=eid)


class AttendIn(In):
    attended: Annotated[list[UUID], Field(max_length=2000)]
    follow_up: str | None = None


@router.post("/events/{eid}/attendance")
async def attendance(eid: UUID, body: AttendIn, ctx: User):
    if not await ctx.db.val("select app.event_host(%(e)s)", e=eid):
        raise not_found("This event")
    await ctx.db.run("update event_registrations set status = 'attended' where event_id = %(e)s and user_id = any(%(u)s) and status = 'registered'", e=eid, u=body.attended)
    if body.follow_up:
        async with ctx.db.system() as db:
            await db.run("update events set follow_up = %(f)s where id = %(e)s", f=body.follow_up[:5000], e=eid)
            title = await db.val("select title from events where id = %(e)s", e=eid)
            # Only people who were there. Otherwise a host could write to anyone on Afrivexis.
            there = [r["user_id"] for r in await db.all("select user_id from event_registrations where event_id = %(e)s and user_id = any(%(u)s) and status = 'attended'", e=eid, u=body.attended)]
        for u in there:
            await notify(ctx.db, u, "events", f"Follow-up: {title}", body.follow_up[:2000], f"/events/{eid}", f"follow:{eid}")
    return {"ok": True}

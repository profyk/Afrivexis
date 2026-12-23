"""Everything on the public website and app that staff can change without a release."""
import json
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import EmailStr, StringConstraints, TypeAdapter, ValidationError

from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import queue_email
from ..publishing import put_live
from .common import In, Page, Short, Size, Text
from .support import open_ticket

router = APIRouter(prefix="/site", tags=["website"])
desk = APIRouter(prefix="/desk/site", tags=["website desk"])


@router.get("")
async def site(ctx: Public):
    """One call gives the website and the app all their wording, notices and links."""
    return {
        "fields": {r["key"]: r["value"] for r in await ctx.db.all("select key, value from site_fields")},
        "notices": await ctx.db.all("select id, title, body, link, level, surface, ends_at from site_notices where status = 'live' and now() between starts_at and ends_at and not signed_in_only order by (level = 'incident') desc, starts_at desc"),
        "redirects": {r["from_path"]: r["to_path"] for r in await ctx.db.all("select from_path, to_path from site_redirects")},
        "legal": await ctx.db.all("select d.slug, d.title, a.version, a.effective_on, a.needs_legal_review from legal_documents d join articles a on a.kind = 'legal' and a.slug = d.slug and a.status = 'published' order by d.sort"),
        "pages": await ctx.db.all("select slug, title from articles where kind = 'page' and status = 'published' order by sort, title"),
    }


@router.get("/notices")
async def notices(ctx: User):
    return await ctx.db.all("select id, title, body, link, level, surface, ends_at from site_notices where status = 'live' and now() between starts_at and ends_at order by (level = 'incident') desc, starts_at desc")


class ContactIn(In):
    topic: Literal["general", "support", "privacy", "paia", "partnership", "press", "report"]
    name: Short
    email: EmailStr
    message: Text
    website: str = ""  # hidden from people; only automated senders fill it in


@router.post("/contact", status_code=201)
async def contact(body: ContactIn, ctx: Public):
    await ctx.limit("contact", 5, 3600)
    if body.website:
        return {"ref": "M-00000000"}
    if body.topic == "support":  # one place for questions, so nobody has to look in two
        t = await open_ticket(ctx, category="other", message=body.message, subject=None, name=body.name, email=body.email, channel="form")
        return {"ref": t["ref"]}
    async with ctx.db.system() as db:
        # Privacy and PAIA requests get a working deadline well inside the 30 days the law allows.
        row = await db.insert("contact_messages", "id, ref", topic=body.topic, name=body.name, email=body.email, message=body.message, user_id=ctx.maybe_user["id"] if ctx.maybe_user else None,
                              due_on=date.today() + timedelta(days=20 if body.topic in ("privacy", "paia") else 3))
    await queue_email(ctx.db, body.email, "account", f"We received your message ({row['ref']})", "Thank you for writing to Afrivexis. A person will read your message and reply to this address.", None)
    return {"ref": row["ref"]}


# ---------- Staff: wording ----------
class Item(In):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    url: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^(/|https://)[^\s<>\"]*$", max_length=500)] | None = None


def check_value(f: dict[str, Any], v: Any) -> Any:
    """Each field accepts only its own kind of value, so a mistake cannot break the page."""
    k = f["kind"]
    try:
        if k == "items":
            v = [i.model_dump(exclude_none=True) for i in TypeAdapter(list[Item]).validate_python(v)]
            if len(v) > 12:
                raise ValueError
        elif k == "toggle":
            v = TypeAdapter(bool).validate_python(v)
        else:
            v = TypeAdapter(Annotated[str, StringConstraints(strip_whitespace=True, max_length=f["max_length"])]).validate_python(v)
            if v and k == "email":
                v = TypeAdapter(EmailStr).validate_python(v)
            if v and k == "url" and not v.startswith("https://"):
                raise ValueError
    except (ValidationError, ValueError) as e:
        raise invalid("value", f"This is not a valid {k} for “{f['label']}”.") from e
    if f["required"] and not v:
        raise invalid("value", f"“{f['label']}” cannot be empty.")
    return v


@desk.get("/fields")
async def fields(ctx: User):
    await ctx.require_staff("site.edit")
    return await ctx.db.all("""select f.*, (select json_build_object('id', c.id, 'value', c.value, 'status', c.status, 'note', c.note, 'publish_at', c.publish_at, 'mine', c.author_id = app.uid(), 'author', p.display_name)
        from site_changes c left join people p on p.id = c.author_id where c.key = f.key and c.status in ('draft','in_review','scheduled') order by c.created_at desc limit 1) as pending from site_fields f order by f.sort""")


@desk.get("/fields/{key}/history")
async def history(key: str, ctx: User):
    await ctx.require_staff("site.edit")
    return await ctx.db.all("select c.id, c.value, c.note, c.status, c.publish_at, c.published_at, c.created_at, a.display_name as author, r.display_name as reviewer from site_changes c left join people a on a.id = c.author_id left join people r on r.id = c.reviewer_id where c.key = %(k)s order by c.created_at desc limit 50", k=key)


class ChangeIn(In):
    value: Any
    note: Annotated[str, StringConstraints(max_length=500)] | None = None


@desk.post("/fields/{key}", status_code=201)
async def propose(key: str, body: ChangeIn, ctx: User):
    await ctx.require_staff("site.edit")
    f = await ctx.db.one("select * from site_fields where key = %(k)s", k=key)
    if not f:
        raise not_found("This field")
    v = check_value(f, body.value)
    async with ctx.db.system() as db:  # a new proposal replaces an unfinished one
        await db.run("update site_changes set status = 'refused' where key = %(k)s and status in ('draft','in_review','scheduled')", k=key)
        row = await db.one("insert into site_changes (key, value, note, status, author_id) values (%(k)s, %(v)s::text::jsonb, %(n)s, 'in_review', %(u)s) returning id", k=key, v=json.dumps(v), n=body.note, u=ctx.uid)
    assert row
    await ctx.audit("site.proposed", target=("site_field", key), changes={"from": f["value"], "to": v}, reason=body.note)
    return {**row, "needs_second_person": f["second_person"]}


class PublishIn(In):
    publish_at: datetime | None = None


async def _change(ctx: Ctx, cid: UUID) -> dict[str, Any]:
    c = await ctx.db.one("select c.*, f.second_person, f.label, f.value as live from site_changes c join site_fields f using (key) where c.id = %(c)s", c=cid)
    if not c:
        raise not_found("This change")
    return c


@desk.post("/changes/{cid}/publish")
async def publish(cid: UUID, body: PublishIn, ctx: User):
    await ctx.require_staff("site.publish")
    c = await _change(ctx, cid)
    if c["status"] not in ("in_review", "draft", "scheduled"):
        raise conflict("not_waiting", "This change has already been dealt with.")
    if c["second_person"] and c["author_id"] == ctx.uid:
        raise forbidden("Company and contact details need a second person to publish them.")
    later = body.publish_at and body.publish_at > datetime.now(UTC)
    async with ctx.db.system() as db:
        await db.run("update site_changes set reviewer_id = %(u)s, status = %(s)s, publish_at = %(p)s where id = %(c)s", u=ctx.uid, s="scheduled" if later else "in_review", p=body.publish_at if later else None, c=cid)
        if not later:
            await put_live(db, c)
    await ctx.audit("site.scheduled" if later else "site.published", target=("site_field", c["key"]), changes={"from": c["live"], "to": c["value"], "at": body.publish_at})
    return {"status": "scheduled" if later else "published"}


@desk.post("/changes/{cid}/discard")
async def discard(cid: UUID, ctx: User):
    await ctx.require_staff("site.edit")
    c = await _change(ctx, cid)
    if c["author_id"] != ctx.uid and not await ctx.staff_can("site.publish"):
        raise forbidden()
    async with ctx.db.system() as db:
        if not await db.run("update site_changes set status = 'refused' where id = %(c)s and status in ('draft','in_review','scheduled')", c=cid):
            raise conflict("not_waiting", "This change has already been dealt with.")
    await ctx.audit("site.discarded", target=("site_field", c["key"]))
    return {"ok": True}


@desk.post("/changes/{cid}/restore", status_code=201)
async def restore(cid: UUID, ctx: User):
    """Puts an earlier value forward again. It follows the same publishing rule as any change."""
    c = await _change(ctx, cid)
    return await propose(c["key"], ChangeIn(value=c["value"], note=f"Restores the version of {c['created_at']:%d %B %Y}"), ctx)


# ---------- Staff: notices and redirects ----------
class NoticeIn(In):
    title: Short
    body: Annotated[str, StringConstraints(max_length=600)] = ""
    link: str | None = None
    level: Literal["info", "warning", "incident"] = "info"
    surface: Literal["website", "app", "both"] = "both"
    signed_in_only: bool = False
    starts_at: datetime | None = None
    ends_at: datetime


@desk.get("/notices")
async def all_notices(ctx: User):
    await ctx.require_staff("site.edit")
    return await ctx.db.all("select n.*, p.display_name as author from site_notices n left join people p on p.id = n.created_by order by n.created_at desc limit 100")


@desk.post("/notices", status_code=201)
async def add_notice(body: NoticeIn, ctx: User):
    await ctx.require_staff("site.edit")
    vals = body.model_dump()
    vals["starts_at"] = body.starts_at or datetime.now(UTC)
    if body.link and not body.link.startswith(("/", "https://")):
        raise invalid("link", "Use a page on this site or an https address.")
    if body.ends_at <= vals["starts_at"]:
        raise invalid("ends_at", "The end must be after the start.")
    row = await ctx.db.insert("site_notices", created_by=ctx.uid, **vals)
    await ctx.audit("notice.created", target=("notice", row["id"]), changes={"title": body.title})
    return row


class NoticeStatus(In):
    status: Literal["live", "ended"]


@desk.post("/notices/{nid}/status")
async def notice_status(nid: UUID, body: NoticeStatus, ctx: User):
    await ctx.require_staff("site.publish")
    if not await ctx.db.update("site_notices", {"id": nid}, {"status": body.status}, "id"):
        raise not_found("This notice")
    await ctx.audit(f"notice.{body.status}", target=("notice", nid))
    return {"ok": True}


class RedirectIn(In):
    from_path: Annotated[str, StringConstraints(pattern=r"^/[a-z0-9/_-]+$", max_length=200)]
    to_path: Annotated[str, StringConstraints(pattern=r"^/([A-Za-z0-9_#?-][A-Za-z0-9/_#?=&-]*)?$", max_length=300)]


@desk.get("/redirects")
async def redirects(ctx: User):
    await ctx.require_staff("site.edit")
    return await ctx.db.all("select * from site_redirects order by from_path")


@desk.put("/redirects")
async def set_redirect(body: RedirectIn, ctx: User):
    await ctx.require_staff("site.publish")
    if body.from_path == body.to_path or await ctx.db.val("select 1 from site_redirects where from_path = %(t)s", t=body.to_path):
        raise conflict("loop", "This would send people round in a loop.")
    await ctx.db.run("insert into site_redirects (from_path, to_path, created_by) values (%(f)s, %(t)s, %(u)s) on conflict (from_path) do update set to_path = excluded.to_path", f=body.from_path, t=body.to_path, u=ctx.uid)
    await ctx.audit("redirect.saved", target=("redirect", body.from_path), changes={"to": body.to_path})
    return {"ok": True}


@desk.post("/redirects/remove")
async def drop_redirect(body: RedirectIn, ctx: User):
    await ctx.require_staff("site.publish")
    await ctx.db.run("delete from site_redirects where from_path = %(f)s", f=body.from_path)
    await ctx.audit("redirect.removed", target=("redirect", body.from_path))
    return {"ok": True}


# ---------- Staff: messages from the website ----------
@desk.get("/inbox")
async def inbox(ctx: User, status: Literal["open", "in_progress", "done", "spam"] = "open", page: Page = 1, size: Size = 30):
    await ctx.require_staff("inbox.handle")
    return await ctx.db.page("select m.*, p.display_name as assignee, count(*) over() as total_ from contact_messages m left join people p on p.id = m.assigned_to where m.status = %(s)s order by m.due_on, m.created_at", page, size, s=status)


class InboxIn(In):
    status: Literal["open", "in_progress", "done", "spam"] | None = None
    notes: str | None = None
    reply: Text | None = None


@desk.post("/inbox/{mid}")
async def handle(mid: UUID, body: InboxIn, ctx: User):
    await ctx.require_staff("inbox.handle")
    vals: dict[str, Any] = {k: v for k, v in {"status": body.status, "notes": body.notes}.items() if v is not None}
    if body.status in ("in_progress", "done"):
        vals["assigned_to"] = ctx.uid
    if body.status in ("done", "spam"):
        vals["closed_at"] = datetime.now(UTC)
    m = await ctx.db.update("contact_messages", {"id": mid}, vals, "id, ref, email, topic")
    if not m:
        raise not_found("This message")
    if body.reply:
        await queue_email(ctx.db, m["email"], "account", f"Reply from Afrivexis ({m['ref']})", body.reply, None)
    await ctx.audit("inbox.handled", target=("contact_message", mid), changes={"status": body.status, "replied": bool(body.reply)})
    return {"ok": True}


# ---------- Staff: legal and compliance ----------
legal = APIRouter(prefix="/desk/compliance", tags=["legal and compliance"])


@legal.get("")
async def overview(ctx: User):
    await ctx.require_staff("compliance.manage", "legal.publish")
    db = ctx.db
    docs = await db.all("""select d.*, l.id as live_id, l.version, l.effective_on, l.needs_legal_review, l.last_reviewed_on, n.id as next_id, n.version as next_version, n.status as next_status, n.publish_at as next_at
        from legal_documents d left join articles l on l.kind = 'legal' and l.slug = d.slug and l.status = 'published'
        left join lateral (select id, version, status, publish_at from articles x where x.kind = 'legal' and x.slug = d.slug and x.status in ('draft','in_review','scheduled') order by created_at desc limit 1) n on true order by d.sort""")
    async with db.system():
        active = await db.val("select count(*) from users where status = 'active'")
        for d in docs:
            if d["must_accept"] and d["version"]:
                d["accepted"], d["active_accounts"] = await db.val("select count(distinct c.user_id) from user_consents c join users u on u.id = c.user_id and u.status = 'active' where c.document = %(s)s and c.version = %(v)s and c.granted", s=d["slug"], v=d["version"]), active
    return {"documents": docs, "register": await db.all("select r.*, p.display_name as owner from compliance_register r left join people p on p.id = r.owner_user order by (r.status = 'done'), r.sort"),
            "incidents": await db.all("select i.*, p.display_name as lead from incidents i left join people p on p.id = i.lead_user order by (i.status = 'closed'), i.discovered_at desc limit 50")}


@legal.get("/documents/{slug}/acceptances")
async def acceptances(slug: Literal["terms", "privacy"], ctx: User, page: Page = 1, size: Size = 50):
    """Proof of who accepted which version, by account number rather than name."""
    await ctx.require_staff("compliance.manage")
    async with ctx.db.system() as db:
        return await db.page("select user_id, version, created_at, count(*) over() as total_ from user_consents where document = %(d)s and granted order by id desc", page, size, d=slug)


class RegisterIn(In):
    status: Literal["not_started", "in_progress", "done", "not_applicable"]
    owner_user: UUID | None = None
    due_on: date | None = None
    renews_on: date | None = None
    evidence: str | None = None
    lawyer_confirmed: bool = False


@legal.put("/register/{rid}")
async def set_item(rid: UUID, body: RegisterIn, ctx: User):
    await ctx.require_staff("compliance.manage")
    if body.status == "done" and not (body.evidence or "").strip():
        raise invalid("evidence", "Say where the proof is kept, such as a certificate number.")
    vals = body.model_dump() | {"done_on": date.today() if body.status == "done" else None}
    if not await ctx.db.update("compliance_register", {"id": rid}, vals, "id"):
        raise not_found("This item")
    await ctx.audit("compliance_register.updated", target=("compliance_register", rid), changes={"status": body.status, "due_on": body.due_on})
    return {"ok": True}


class IncidentIn(In):
    title: Short
    kind: Literal["personal_data", "security", "outage", "fraud"]
    severity: Literal["low", "medium", "high"]
    details: Text
    discovered_at: datetime
    people_affected: int | None = None
    status: Literal["open", "contained", "closed"] = "open"
    regulator_told_at: datetime | None = None
    people_told_at: datetime | None = None
    lessons: str | None = None


def _incident_ok(b: IncidentIn) -> None:
    if b.kind == "personal_data" and b.status == "closed" and not (b.regulator_told_at and b.people_told_at):
        raise conflict("not_reported", "Record when the Information Regulator and the affected people were told before closing this.")


@legal.post("/incidents", status_code=201)
async def add_incident(body: IncidentIn, ctx: User):
    await ctx.require_staff("compliance.manage")
    _incident_ok(body)
    row = await ctx.db.insert("incidents", created_by=ctx.uid, lead_user=ctx.uid, **body.model_dump())
    await ctx.audit("incident.recorded", target=("incident", row["id"]), changes={"kind": body.kind, "severity": body.severity})
    return row


@legal.put("/incidents/{iid}")
async def edit_incident(iid: UUID, body: IncidentIn, ctx: User):
    await ctx.require_staff("compliance.manage")
    _incident_ok(body)
    if not await ctx.db.update("incidents", {"id": iid}, body.model_dump(), "id"):
        raise not_found("This incident")
    await ctx.audit("incident.updated", target=("incident", iid), changes={"status": body.status, "severity": body.severity}, reason=body.lessons)
    return {"ok": True}

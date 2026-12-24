"""Credit for people who find a mineral, invent something or keep old knowledge alive.

A report is private. Sending it dates the words and the pictures with a fingerprint, so the person can later show what Afrivexis received and when.
That is proof of a date. It is not a patent, a licence or a right to a mineral, and no answer here may promise one.
Public credit is a second, separate step that the person asks for and can take back."""
import hashlib
import json
import re
import secrets
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Form, UploadFile
from pydantic import Field, StringConstraints

from .. import files, pictures
from ..config import settings
from ..context import Ctx, Public, User
from ..db import Db
from ..errors import ApiError, conflict, invalid, not_found
from ..forbidden import found
from ..notify import notify
from .common import AFRICA, In, Page, Reason, Short, Size

router = APIRouter(prefix="/credit", tags=["credit"])
desk = APIRouter(prefix="/desk/credit", tags=["credit"])
Kind = Literal["mineral", "invention", "knowledge"]
Story = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20000)]
Ref = Annotated[str, Field(pattern="^AFX-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$")]
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # none that look alike on paper
MOST, PICTURES, STEPS = 50, 12, 60
SHOWN = "h.slug, h.name, h.title, h.story, h.country_code, h.kind, h.checked, h.shown_at"


class ReportIn(In):
    kind: Kind
    title: Short
    story: Story
    country_code: Annotated[str, Field(pattern="^[A-Z]{2}$")]
    mineral: Annotated[str, Field(max_length=41)] | None = None
    happened_on: date | None = None
    others: Annotated[str, Field(max_length=1000)] | None = None
    place: Annotated[str, Field(max_length=1000)] | None = None
    share_place: bool = False
    protection: Literal["none", "provisional", "granted", "unsure"] | None = None
    told_officials: bool = False


async def _checked(ctx: Ctx, body: ReportIn) -> dict[str, Any]:
    if body.country_code not in AFRICA:
        raise invalid("country_code", "Choose a country in Africa.")
    if body.happened_on and body.happened_on > date.today():
        raise invalid("happened_on", "Choose a day that has passed.")
    if body.mineral and not await ctx.db.val("select 1 from minerals where slug = %(m)s", m=body.mineral):
        raise invalid("mineral", "Choose a mineral from the list, or leave it open.")
    row = body.model_dump()
    if body.kind != "mineral":
        row |= {"mineral": None, "told_officials": False}
    if body.kind != "invention":
        row["protection"] = None
    if not (body.place or "").strip():
        row |= {"place": None, "share_place": False}
    return row


async def _own(ctx: Ctx, rid: UUID) -> dict[str, Any]:
    await ctx.feature("credit")
    r = await ctx.db.one("select * from credit_reports where id = %(r)s and user_id = %(u)s", r=rid, u=ctx.uid)
    if not r:
        raise not_found("This report")
    return r


async def _step(db: Db, r: dict[str, Any], kind: str, body: str, by: UUID, staff: bool = False, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Dates one step. The record holds the fingerprint of the step before and of every new picture."""
    await db.run("select 1 from credit_reports where id = %(r)s for update", r=r["id"])  # two steps at once would break the chain
    last = await db.one("select step, digest from credit_entries where report_id = %(r)s order by step desc limit 1", r=r["id"])
    step, now = (last["step"] if last else 0) + 1, datetime.now(UTC)
    if step > STEPS:
        raise conflict("too_many", "This report is full. Start a new one and name this reference in it.")
    new = [] if staff else await db.all("update credit_pictures set entry_step = %(s)s where report_id = %(r)s and entry_step is null returning about, sha256", s=step, r=r["id"])
    record = json.dumps({"reference": r["ref"], "step": step, "kind": kind, "received_at": now.isoformat(timespec="seconds"), "text": body, "pictures": sorted(new, key=lambda p: p["sha256"]), "step_before": last["digest"] if last else None, **(extra or {})}, ensure_ascii=False, sort_keys=True, indent=1, default=str)
    row = await db.insert("credit_entries", "step, digest, made_at", report_id=r["id"], step=step, kind=kind, body=body, by_staff=staff, author_id=by, made_at=now, record=record, digest=hashlib.sha256(record.encode()).hexdigest())
    return row


# ---------- What everyone sees ----------
@router.get("")
async def wall(ctx: Public, kind: Kind | None = None, country: str | None = None, page: Page = 1, size: Size = 20):
    """People who asked for public credit, after our team read it."""
    await ctx.feature("credit")
    return await ctx.db.page(f"select {SHOWN}, count(*) over() as total_ from credit_honours h where h.status = 'shown' and (%(k)s::text is null or h.kind = %(k)s) and (%(c)s::text is null or h.country_code = %(c)s) order by h.shown_at desc, h.id", page, size, k=kind, c=country)  # noqa: S608


@router.get("/check")
async def check(ref: Ref, digest: Annotated[str, Field(pattern="^[0-9a-f]{64}$")], ctx: Public):
    """Anybody who holds both the reference and the fingerprint can ask if they match. The answer is a date, never the content."""
    await ctx.feature("credit")
    await ctx.limit("credit_check", 30, 3600)
    async with ctx.db.system() as db:
        found = await db.one("select e.made_at, e.step, e.by_staff from credit_entries e join credit_reports r on r.id = e.report_id where r.ref = %(r)s and e.digest = %(d)s", r=ref, d=digest)
    return {"match": bool(found), **(found or {})}


@router.get("/people/{slug}")
async def honour(slug: str, ctx: Public):
    await ctx.feature("credit")
    h = await ctx.db.one(f"select {SHOWN} from credit_honours h where h.slug = %(s)s and h.status = 'shown'", s=slug)  # noqa: S608
    if not h:
        raise not_found("This page")
    return h


# ---------- The person's own reports ----------
@router.get("/mine")
async def mine(ctx: User):
    await ctx.feature("credit")
    return await ctx.db.all("""select r.id, r.ref, r.kind, r.title, r.status, r.sent_at, r.created_at, h.status as honour, exists (select 1 from credit_entries e where e.report_id = r.id and e.by_staff) as answered
        from credit_reports r left join credit_honours h on h.report_id = r.id where r.user_id = %(u)s order by r.created_at desc""", u=ctx.uid)


@router.post("/mine", status_code=201)
async def start(body: ReportIn, ctx: User):
    await ctx.feature("credit")
    await ctx.limit("credit", 20, 86400)
    row = await _checked(ctx, body)
    async with ctx.db.system() as db:
        if await db.val("select count(*) from credit_reports where user_id = %(u)s", u=ctx.uid) >= MOST:
            raise conflict("too_many", f"You have reached the limit of {MOST} reports. Remove a draft first.")
        ref = "AFX-" + "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(2))
        new = await db.insert("credit_reports", "id, ref", user_id=ctx.uid, ref=ref, **row)
    await ctx.audit("credit.started", target=("credit_report", new["id"]), changes={"kind": body.kind})
    return new


@router.get("/mine/{rid}")
async def one(rid: UUID, ctx: User):
    r = await _own(ctx, rid)
    r["steps"] = await ctx.db.all("select step, kind, body, by_staff, made_at, record, digest from credit_entries where report_id = %(r)s order by step", r=rid)
    r["pictures"] = await ctx.db.all("select id, about, entry_step, sha256 from credit_pictures where report_id = %(r)s order by created_at", r=rid)
    r["honour"] = await ctx.db.one("select slug, name, title, story, status, checked, note, shown_at from credit_honours where report_id = %(r)s", r=rid)
    async with ctx.db.system() as db:  # the person may know when our team opened the report, not who did
        r["opened"] = [x["day"] for x in await db.all("select distinct created_at::date as day from audit_logs where target_type = 'credit_report' and target_id = %(r)s and action = 'credit.opened' order by day desc limit 20", r=str(rid))]
    r["sender"] = ctx.user["display_name"]
    return r


@router.put("/mine/{rid}")
async def edit(rid: UUID, body: ReportIn, ctx: User):
    r = await _own(ctx, rid)
    if r["status"] != "draft":
        raise conflict("already_sent", "This report has its date and can’t be changed. Add a new step instead.")
    row = await _checked(ctx, body)
    async with ctx.db.system() as db:
        await db.update("credit_reports", {"id": rid, "status": "draft"}, row)
    return {"ok": True}


@router.post("/mine/{rid}/pictures", status_code=201)
async def add_picture(rid: UUID, ctx: User, file: UploadFile, about: Annotated[str, Form(min_length=2, max_length=200)]):
    """Drawn again before it is kept, so the place where the photo was taken is not in it. Stored privately."""
    await _own(ctx, rid)
    if not settings().pictures_enabled:
        raise ApiError(503, "pictures_off", "Pictures cannot be saved yet.")
    await ctx.limit("picture", 60, 3600)
    if await ctx.db.val("select count(*) from credit_pictures where report_id = %(r)s", r=rid) >= PICTURES:
        raise conflict("too_many", f"A report can hold {PICTURES} pictures.")
    data = await file.read(settings().max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings().max_upload_mb * 1024 * 1024:
        raise invalid("file", f"Pictures can be up to {settings().max_upload_mb} MB.")
    async with ctx.db.away():
        clean = (await pictures.redraw(data))[0]
        path, digest = await files.store(clean, "image/webp", f"credit/{rid}")
    async with ctx.db.system() as db:
        return await db.insert("credit_pictures", report_id=rid, about=about.strip(), path=path, sha256=digest, size_bytes=len(clean))


async def _picture(db: Db, rid: UUID, pid: UUID) -> dict[str, str]:
    p = await db.one("select path from credit_pictures where id = %(p)s and report_id = %(r)s", p=pid, r=rid)
    if not p:
        raise not_found("This picture")
    return p


async def _open_picture(ctx: Ctx, path: str) -> dict[str, str]:
    async with ctx.db.away():
        return {"url": await files.link({"path": path, "filename": "picture.webp"}, 300)}


@router.get("/mine/{rid}/pictures/{pid}")
async def picture(rid: UUID, pid: UUID, ctx: User):
    await _own(ctx, rid)
    return await _open_picture(ctx, (await _picture(ctx.db, rid, pid))["path"])


@router.delete("/mine/{rid}/pictures/{pid}")
async def drop_picture(rid: UUID, pid: UUID, ctx: User):
    await _own(ctx, rid)
    async with ctx.db.system() as db:
        gone = await db.one("delete from credit_pictures where id = %(p)s and report_id = %(r)s and entry_step is null returning path", p=pid, r=rid)
    if not gone:
        raise conflict("already_sent", "This picture is part of a dated step and stays with it.")
    await files.remove([gone["path"]])
    return {"ok": True}


class SendIn(In):
    true_words: bool = False     # what I write is true, and I name the people who helped
    understands: bool = False    # proof of a date is not a patent, a licence or a mineral right


@router.post("/mine/{rid}/send")
async def send(rid: UUID, body: SendIn, ctx: User):
    r = await _own(ctx, rid)
    if r["status"] != "draft":
        raise conflict("already_sent", "You sent this report already.")
    if not body.true_words:
        raise invalid("true_words", "Confirm that your words are true and that you named the people who helped.")
    if not body.understands:
        raise invalid("understands", "Confirm that you know what the date proves, and what it does not.")
    facts = {k: r[k] for k in ("kind", "title", "country_code", "mineral", "happened_on", "others", "place", "protection") if r[k] is not None}
    async with ctx.db.system() as db:
        if not await db.run("update credit_reports set status = 'sent', sent_at = now() where id = %(r)s and status = 'draft'", r=rid):
            raise conflict("already_sent", "You sent this report already.")
        step = await _step(db, r, "sent", r["story"], ctx.uid, extra={"report": facts, "sender": ctx.user["display_name"]})
    await ctx.audit("credit.sent", target=("credit_report", rid), changes={"digest": step["digest"]})
    # The email is a second copy of the date that Afrivexis can't change.
    await notify(ctx.db, ctx.uid, "account", f"We received your report {r['ref']}", f"Keep this message. It shows that we received your report on {step['made_at']:%d %B %Y at %H:%M} (universal time).\n\nReference: {r['ref']}\nFingerprint: {step['digest']}\n\nThis proves a date. It is not a patent, a licence or a right to a mineral.", f"/credit/mine/{rid}")
    return step


class AddIn(In):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20000)]


@router.post("/mine/{rid}/steps", status_code=201)
async def add(rid: UUID, body: AddIn, ctx: User):
    r = await _own(ctx, rid)
    if r["status"] == "draft":
        raise conflict("not_sent", "Send the report first.")
    await ctx.limit("credit_step", 30, 86400)
    async with ctx.db.system() as db:
        step = await _step(db, r, "added", body.body, ctx.uid)
        await db.run("update credit_reports set status = 'sent' where id = %(r)s", r=rid)  # our team reads it again
    await ctx.audit("credit.added", target=("credit_report", rid), changes={"digest": step["digest"]})
    return step


class PlaceIn(In):
    share_place: bool


@router.put("/mine/{rid}/place")
async def share_place(rid: UUID, body: PlaceIn, ctx: User):
    r = await _own(ctx, rid)
    async with ctx.db.system() as db:
        await db.run("update credit_reports set share_place = %(s)s where id = %(r)s", s=body.share_place and bool(r["place"]), r=rid)
    await ctx.audit("credit.place_shared" if body.share_place else "credit.place_kept", target=("credit_report", rid))
    return {"ok": True}


@router.delete("/mine/{rid}")
async def remove(rid: UUID, ctx: User):
    """Everything goes, also the proof. The screen says so before the person decides."""
    await _own(ctx, rid)
    async with ctx.db.system() as db:
        paths = [p["path"] for p in await db.all("select path from credit_pictures where report_id = %(r)s", r=rid)]
        await db.run("delete from credit_reports where id = %(r)s", r=rid)
    await ctx.audit("credit.removed", target=("credit_report", rid))
    await files.remove(paths)
    return {"ok": True}


# ---------- Public credit ----------
class HonourIn(In):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    title: Short
    story: Story
    adult: bool = False          # everybody who is named is 18 or older and agrees
    understands: bool = False    # the world will read it
    open_invention: bool = False   # an invention without a patent application may lose its chance of one
    community: bool = False      # the community agrees that its knowledge is told


@router.put("/mine/{rid}/honour")
async def ask_honour(rid: UUID, body: HonourIn, ctx: User):
    r = await _own(ctx, rid)
    if r["status"] == "draft":
        raise conflict("not_sent", "Send the report first, so it has its date.")
    if not body.adult:
        raise invalid("adult", "Confirm that everybody you name is 18 or older and agrees.")
    if not body.understands:
        raise invalid("understands", "Confirm that everybody in the world may read this.")
    if r["kind"] == "invention" and r["protection"] not in ("provisional", "granted") and not body.open_invention:
        raise invalid("open_invention", "Telling the world can end your chance of a patent. Speak to the patent office first, or confirm that you accept this.")
    if r["kind"] == "knowledge" and not body.community:
        raise invalid("community", "Confirm that the community agrees that its knowledge is told.")
    if r["place"] and len(r["place"]) > 5 and r["place"].lower() in f"{body.title} {body.story}".lower():
        raise invalid("story", "Your public story names the exact place. Write only the country or the province.")
    async with ctx.db.system() as db:
        slug = f"{re.sub(r'[^a-z0-9]+', '-', body.title.lower()).strip('-')[:60] or 'credit'}-{secrets.token_hex(3)}"
        await db.run("""insert into credit_honours (report_id, slug, name, title, story, country_code, kind, adult, understands) values (%(r)s, %(s)s, %(n)s, %(t)s, %(b)s, %(c)s, %(k)s, true, true)
            on conflict (report_id) do update set name = excluded.name, title = excluded.title, story = excluded.story, status = 'waiting', checked = null, note = null, reviewed_by = null, reviewed_at = null, shown_at = null""", r=rid, s=slug, n=body.name, t=body.title, b=body.story, c=r["country_code"], k=r["kind"])
    await ctx.audit("credit.honour_asked", target=("credit_report", rid), changes={"open_invention": body.open_invention, "community": body.community})
    return {"status": "waiting"}


@router.delete("/mine/{rid}/honour")
async def withdraw(rid: UUID, ctx: User):
    await _own(ctx, rid)
    async with ctx.db.system() as db:
        if not await db.run("update credit_honours set status = 'withdrawn', shown_at = null where report_id = %(r)s and status <> 'withdrawn'", r=rid):
            raise not_found("Your public credit")
    await ctx.audit("credit.honour_withdrawn", target=("credit_report", rid))
    return {"ok": True}


# ---------- Our team ----------
QUEUE = """from credit_reports r left join credit_honours h on h.report_id = r.id where r.status <> 'draft' and app.staff_in('credit.handle', r.country_code)"""


@desk.get("")
async def queue(ctx: User, show: Literal["open", "all"] = "open", page: Page = 1, size: Size = 30):
    """A list without the content. Reading a report is a step of its own, and it is written down."""
    await ctx.require_staff("credit.handle")
    async with ctx.db.system() as db:
        return await db.page(f"""select r.id, r.ref, r.kind, r.country_code, r.mineral, r.status, r.sent_at, h.status as honour, count(*) over() as total_ {QUEUE}
            and (%(s)s = 'all' or r.status in ('sent','reading') or h.status = 'waiting') order by r.status not in ('sent','reading') and h.status is distinct from 'waiting', r.sent_at""", page, size, s=show)  # noqa: S608


async def _read(ctx: Ctx, db: Db, rid: UUID) -> dict[str, Any]:
    await ctx.require_staff("credit.handle")
    r = await db.one("select r.*, u.display_name as sender from credit_reports r join users u on u.id = r.user_id where r.id = %(r)s and r.status <> 'draft' and app.staff_in('credit.handle', r.country_code)", r=rid)
    if not r:
        raise not_found("This report")
    if r["user_id"] == ctx.uid:
        raise conflict("own_report", "Another colleague must handle your own report.")
    return r


@desk.get("/{rid}")
async def open_(rid: UUID, ctx: User):
    async with ctx.db.system() as db:
        r = await _read(ctx, db, rid)
        r["has_place"] = r["place"] is not None
        if not r["share_place"]:
            r["place"] = None
        r["steps"] = await db.all("select step, kind, body, by_staff, made_at from credit_entries where report_id = %(r)s order by step", r=rid)
        r["pictures"] = await db.all("select id, about from credit_pictures where report_id = %(r)s and entry_step is not null order by created_at", r=rid)
        r["honour"] = await db.one("select name, title, story, status, checked, note from credit_honours where report_id = %(r)s", r=rid)
        if r["status"] == "sent":
            await db.run("update credit_reports set status = 'reading' where id = %(r)s", r=rid)
            r["status"] = "reading"
    r.pop("user_id")
    offer = found(r["title"], *(s["body"] for s in r["steps"] if not s["by_staff"]))   # a report is never refused for it, but our team should know
    r["trade_words"] = offer.code if offer else None
    await ctx.audit("credit.opened", target=("credit_report", rid), changes={"place_seen": r["place"] is not None})
    return r


@desk.get("/{rid}/pictures/{pid}")
async def staff_picture(rid: UUID, pid: UUID, ctx: User):
    async with ctx.db.system() as db:
        await _read(ctx, db, rid)
        p = await _picture(db, rid, pid)
    return await _open_picture(ctx, p["path"])


class AnswerIn(In):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=8000)]
    close: bool = False


@desk.post("/{rid}/answer")
async def answer(rid: UUID, body: AnswerIn, ctx: User):
    async with ctx.db.system() as db:
        r = await _read(ctx, db, rid)
        await _step(db, r, "answer", body.body, ctx.uid, staff=True)
        await db.run("update credit_reports set status = %(s)s where id = %(r)s", s="closed" if body.close else "answered", r=rid)
    await ctx.audit("credit.answered", target=("credit_report", rid), changes={"closed": body.close})
    await notify(ctx.db, r["user_id"], "support", f"We answered your report {r['ref']}", "Sign in to read the answer. We keep the content out of this message to protect you.", f"/credit/mine/{rid}")
    return {"ok": True}


class DecideIn(In):
    show: bool
    checked: Annotated[str, Field(max_length=600)] | None = None   # readers see this: what we checked, and what we only heard from the person
    note: Reason


@desk.post("/{rid}/honour")
async def decide(rid: UUID, body: DecideIn, ctx: User):
    if body.show and len((body.checked or "").strip()) < 10:
        raise invalid("checked", "Write what you checked. Readers see it next to the story.")
    async with ctx.db.system() as db:
        r = await _read(ctx, db, rid)
        if not await db.run("""update credit_honours set status = %(s)s, checked = %(c)s, note = %(n)s, reviewed_by = %(u)s, reviewed_at = now(), shown_at = case when %(s)s = 'shown' then now() end
                where report_id = %(r)s and status in ('waiting','shown')""", s="shown" if body.show else "refused", c=body.checked if body.show else None, n=None if body.show else body.note, u=ctx.uid, r=rid):
            raise conflict("not_waiting", "This person did not ask for public credit, or took it back.")
    await ctx.audit("credit.honour_shown" if body.show else "credit.honour_refused", target=("credit_report", rid), reason=body.note)
    await notify(ctx.db, r["user_id"], "support", "Your public credit is online" if body.show else "About your public credit", "Everybody can read your story now. You can take it down whenever you want." if body.show else f"We can’t show it yet. {body.note}", f"/credit/mine/{rid}")
    return {"ok": True}

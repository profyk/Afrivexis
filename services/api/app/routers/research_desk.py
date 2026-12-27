"""The research workspace: review queue, publishing, sources, imports, corrections."""
import json
from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from ..context import User
from ..errors import conflict, forbidden, not_found
from ..importers import run_import
from ..notify import notify, notify_org
from ..search import CATEGORY
from ..sources import confirm_again, must_be_open
from .common import In, Page, Reason, Short, Size, Url
from .opportunities import OppIn, _children, _columns

router = APIRouter(prefix="/research", tags=["research desk"])
Status = Literal["draft", "under_review", "verified_active", "upcoming", "closed", "cancelled", "suspended", "unverified_lead", "archived"]


@router.get("/opportunities")
async def queue(ctx: User, status: Status | None = None, category: CATEGORY | None = None, q: str | None = None, stale: bool = False, page: Page = 1, size: Size = 30):
    await ctx.require_staff("opps.edit")
    async with ctx.db.system() as db:  # the countries this person may work on are named in the query itself
        return await db.page(
        """select o.id, o.ref, o.title, o.category, o.buyer_name, o.country_code, o.status, app.effective_status(o.status, o.closes_at) as shown_status, o.closes_at, o.captured_at, o.last_checked_at, s.name as source, o.created_by = %(u)s as mine,
             (select count(*) from user_reports r where r.target_type = 'opportunity' and r.target_id = o.id and r.status in ('open','investigating')) as reports, count(*) over() as total_
           from opportunities o join data_sources s on s.id = o.source_id
           where o.country_code in (select code from country_config where app.staff_in('opps.edit', code)) and (%(s)s::text is null or o.status = %(s)s) and (%(c)s::text is null or o.category = %(c)s)
             and (%(q)s::text is null or o.search @@ websearch_to_tsquery('english', %(q)s) or o.ref = upper(%(q)s))
             and (not %(st)s or (o.status in ('verified_active','upcoming') and coalesce(o.last_checked_at, o.captured_at) < now() - interval '14 days' and (o.closes_at is null or o.closes_at > now())))
           order by (o.status = 'under_review') desc, o.closes_at nulls last""", page, size, u=ctx.uid, s=status, c=category, q=q, st=stale)


@router.get("/opportunities/{oid}")
async def full(oid: UUID, ctx: User):
    await ctx.require_staff("opps.edit")
    o = await ctx.db.one("select o.*, s.name as source_name from opportunities o join data_sources s on s.id = o.source_id where o.id = %(i)s and app.staff_in('opps.edit', o.country_code)", i=oid)
    if not o:
        raise not_found("This opportunity")
    o.pop("search")
    o["sectors"] = [r["sector_id"] for r in await ctx.db.all("select sector_id from opportunity_sectors where opportunity_id = %(i)s", i=oid)]
    o["requirements"] = await ctx.db.all("select kind, description, mandatory from opportunity_requirements where opportunity_id = %(i)s order by sort", i=oid)
    o["documents"] = await ctx.db.all("select title, url from opportunity_documents where opportunity_id = %(i)s", i=oid)
    o["history"] = await ctx.db.all("select h.*, p.display_name as actor from opportunity_history h left join people p on p.id = h.actor_id where opportunity_id = %(i)s order by h.id desc", i=oid)
    o["source_record"] = await ctx.db.one("select external_id, url, published_at, retrieved_at, content_hash, raw from source_records where opportunity_id = %(i)s order by retrieved_at desc limit 1", i=oid)
    o["possible_duplicates"] = await _duplicates(ctx, o["title"], o["buyer_name"], o["country_code"], oid)
    return o


async def _duplicates(ctx: User, title: str, buyer: str, country: str, skip: UUID | None = None):
    return await ctx.db.all(
        """select id, ref, title, buyer_name, status, closes_at, round(extensions.similarity(title, %(t)s)::numeric, 2) as likeness from opportunities
           where country_code = %(c)s and id is distinct from %(s)s and status <> 'archived' and extensions.similarity(title, %(t)s) > 0.6
             and extensions.similarity(buyer_name, %(b)s) > 0.4 order by 7 desc limit 5""", t=title, b=buyer, c=country, s=skip)


@router.post("/opportunities", status_code=201)
async def create(body: OppIn, ctx: User):
    await ctx.require_staff("opps.edit")
    if not await ctx.db.val("select app.staff_in('opps.edit', %(c)s)", c=body.country_code):
        raise forbidden("Your office does not cover this country.")
    row = await ctx.db.insert("opportunities", "id, ref, status", **_columns(body), status="draft", created_by=ctx.uid)
    await _children(ctx, row["id"], body)
    await ctx.audit("opportunity.created", target=("opportunity", row["id"]))
    return {**row, "possible_duplicates": await _duplicates(ctx, body.title, body.buyer_name, body.country_code, row["id"])}


@router.put("/opportunities/{oid}")
async def edit(oid: UUID, body: OppIn, ctx: User):
    await ctx.require_staff("opps.edit")
    old = await ctx.db.one("select * from opportunities where id = %(i)s and app.staff_in('opps.edit', country_code) for update", i=oid)
    if not old:
        raise not_found("This opportunity")
    vals = _columns(body)
    changes = {k: [old[k], v] for k, v in vals.items() if k in old and str(old[k]) != str(v) and not (k in ("value_min", "value_max") and old[k] is not None and v is not None and float(old[k]) == float(v))}
    important = {"title", "closes_at", "country_code", "source_url", "buyer_name", "value_min", "value_max", "eligibility"} & set(changes)
    if old["status"] == "verified_active" and important:
        # A changed fact needs a fresh check by a second person.
        vals |= {"status": "under_review", "verified_at": None, "verified_by": None}
    await ctx.db.update("opportunities", {"id": oid}, vals, "id")
    await _children(ctx, oid, body, replace=True)
    if changes:
        await ctx.db.run("insert into opportunity_history (opportunity_id, from_status, to_status, note, changes, actor_id) values (%(i)s, %(f)s, %(t)s, 'Details edited', %(c)s::text::jsonb, %(u)s)",
                         i=oid, f=old["status"], t=vals.get("status", old["status"]), c=json.dumps(changes, default=str), u=ctx.uid)
        await ctx.audit("opportunity.edited", target=("opportunity", oid), changes=changes)
    return {"ok": True, "needs_new_review": bool(old["status"] == "verified_active" and important)}


class StatusIn(In):
    status: Status
    note: Reason
    source_opened: bool = False
    dates_checked: bool = False


@router.post("/opportunities/{oid}/status")
async def set_status(oid: UUID, body: StatusIn, ctx: User):
    await ctx.require_staff("opps.edit")
    o = await ctx.db.one("select * from opportunities where id = %(i)s and app.staff_in('opps.edit', country_code) for update", i=oid)
    if not o:
        raise not_found("This opportunity")
    vals: dict = {"status": body.status, "last_checked_at": datetime.now(UTC)}
    if body.status in ("verified_active", "upcoming", "unverified_lead"):
        if not await ctx.db.val("select app.staff_in('opps.publish', %(c)s)", c=o["country_code"]):
            raise forbidden("Only a Reviewer can publish.")
        if o["created_by"] == ctx.uid and await ctx.db.val("select enabled from feature_flags where key = 'second_person_review'"):
            raise forbidden("Someone else must review a record you created.")
        if o["closes_at"] and o["closes_at"] <= vals["last_checked_at"]:
            raise conflict("already_closed", "The closing date has passed, so this cannot be published as open.")
        async with ctx.db.system() as db:
            await must_be_open(db, source_id=o["source_id"], own=bool(o["submitted_by_org"]))
            await must_be_open(db, o["source_url"], own=bool(o["submitted_by_org"]))
    if body.status == "verified_active":
        if not (body.source_opened and body.dates_checked):
            raise conflict("checks_missing", "Confirm that you opened the source and checked the dates.")
        vals |= {"verified_at": vals["last_checked_at"], "verified_by": ctx.uid}
    await ctx.db.val("select set_config('app.note', %(n)s, true)", n=body.note)
    await ctx.db.update("opportunities", {"id": oid}, vals, "id")
    await ctx.audit("opportunity.status", target=("opportunity", oid), changes={"status": [o["status"], body.status]}, reason=body.note)
    if body.status != o["status"] and o["submitted_by_org"]:
        live = body.status in ("verified_active", "unverified_lead", "upcoming")
        await notify_org(ctx.db, o["submitted_by_org"], "opps.submit", "work", f"Your post is live: {o['title']}" if live else f"About your post: {o['title']}", "" if live else f"It is now {body.status.replace('_', ' ')}. {body.note}", f"/opportunities/{oid}" if live else f"/orgs/{o['submitted_by_org']}/listings")
    if body.status != o["status"] and body.status in ("cancelled", "suspended", "closed", "verified_active"):
        async with ctx.db.system() as db:
            watchers = await db.all("select distinct user_id from saved_opportunities where opportunity_id = %(i)s and stage not in ('dismissed','not_won','withdrawn')", i=oid)
        for w in watchers:
            await notify(ctx.db, w["user_id"], "opportunity_changes", f"{o['ref']} is now {body.status.replace('_', ' ')}", o["title"], f"/opportunities/{oid}", f"opp:{oid}:{body.status}:{date.today()}")
    return {"ok": True}


@router.post("/opportunities/{oid}/checked")
async def recheck(oid: UUID, ctx: User):
    """Records that someone opened the source again and nothing changed."""
    await ctx.require_staff("opps.publish")
    if not await ctx.db.run("update opportunities set last_checked_at = now() where id = %(i)s", i=oid):
        raise not_found("This opportunity")
    await ctx.audit("opportunity.rechecked", target=("opportunity", oid))
    return {"ok": True}


# ---------- Sources ----------
class SourceIn(In):
    code: Short
    name: Short
    authority_type: Literal["government", "multilateral", "development_bank", "ngo", "corporate", "chamber", "academic", "media", "member"]
    country_code: str | None = None
    url: Url
    data_categories: list[CATEGORY] = []
    access_method: Literal["api", "bulk_file", "feed", "manual"] = "manual"
    licence: str | None = None
    licence_url: Url | None = None
    attribution: str | None = None
    permission_status: Literal["to_review", "allowed", "allowed_with_attribution", "manual_only", "not_allowed"] = "to_review"
    rate_limit_note: str | None = None
    reliability: Literal["high", "medium", "low", "unknown"] = "unknown"
    import_as: Literal["under_review", "unverified_lead"] = "under_review"
    import_enabled: bool = False
    known_gaps: str | None = None
    notes: str | None = None
    data_owner: str | None = None
    last_reviewed_on: date | None = None


@router.get("/sources")
async def sources(ctx: User):
    await ctx.require_staff("sources.edit", "opps.edit")
    return await ctx.db.all("select s.*, (select count(*) from opportunities o where o.source_id = s.id) as records, (select row_to_json(r) from (select status, started_at, fetched, created, updated, duplicates, failed, error from source_import_runs where source_id = s.id order by started_at desc limit 1) r) as last_run from data_sources s order by s.name")


@router.post("/sources", status_code=201)
async def add_source(body: SourceIn, ctx: User):
    await ctx.require_staff("sources.edit")
    if await ctx.db.val("select 1 from data_sources where code = %(c)s", c=body.code):
        raise conflict("code_used", "Another source uses this code.")
    if body.import_enabled:
        raise conflict("no_importer", "This source has no import program yet. Add records by hand.")
    async with ctx.db.system() as db:
        row = await db.insert("data_sources", added_by=ctx.uid, **body.model_dump())
        await db.run("insert into source_sites (host, source_id) select app.url_host(%(l)s), %(i)s where app.url_host(%(l)s) ~ '[.]' on conflict (host) do nothing", l=body.url, i=row["id"])
    await ctx.audit("source.created", target=("source", row["id"]))
    return row


@router.put("/sources/{sid}")
async def edit_source(sid: UUID, body: SourceIn, ctx: User):
    await ctx.require_staff("sources.edit")
    old = await ctx.db.one("select * from data_sources where id = %(i)s", i=sid)
    if not old:
        raise not_found("This source")
    if body.import_enabled and not old["importer"]:
        raise conflict("no_importer", "This source has no import program yet. Add records by hand.")
    if body.import_enabled and body.permission_status not in ("allowed", "allowed_with_attribution"):
        raise conflict("not_permitted", "Importing needs a permission status of allowed.")
    vals = body.model_dump(exclude={"code"})
    moved = any(str(old[k]) != str(vals[k]) for k in ("name", "url", "authority_type", "country_code", "licence", "permission_status"))
    if body.import_enabled and not old["import_enabled"] and (old["state"] != "confirmed" or moved):
        raise conflict("not_confirmed", "Someone must confirm this source before it is read automatically.")
    async with ctx.db.system() as db:
        await db.update("data_sources", {"id": sid}, vals, "id")
        if moved:
            await confirm_again(db, ctx.uid, old, "Its details were changed.")
    await ctx.audit("source.edited", target=("source", sid), changes={k: [old[k], v] for k, v in vals.items() if str(old[k]) != str(v)})
    return {"ok": True}


@router.get("/sources/{sid}/runs")
async def runs(sid: UUID, ctx: User):
    await ctx.require_staff("sources.edit")
    return {"runs": await ctx.db.all("select * from source_import_runs where source_id = %(i)s order by started_at desc limit 30", i=sid),
            "failed": await ctx.db.all("select external_id, url, error, retrieved_at from source_records where source_id = %(i)s and status = 'failed' order by retrieved_at desc limit 50", i=sid)}


@router.post("/sources/{sid}/run")
async def run_now(sid: UUID, ctx: User):
    await ctx.require_staff("sources.edit")
    await ctx.limit("import", 6, 3600)
    s = await ctx.db.one("select id, code, importer, import_enabled from data_sources where id = %(i)s", i=sid)
    if not s:
        raise not_found("This source")
    if not s["import_enabled"]:
        raise conflict("import_off", "Turn importing on for this source first.")
    await ctx.audit("source.import_started", target=("source", sid))
    return await run_import(s["code"])


# ---------- Corrections ----------
@router.get("/reports")
async def reports(ctx: User, status: Literal["open", "investigating", "corrected", "no_action", "removed"] | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("corrections.handle", "reports.handle")
    data = await ctx.db.page("select id, target_type, target_id, reason, details, status, resolution, created_at, count(*) over() as total_ from user_reports where (%(s)s::text is null and status in ('open','investigating')) or status = %(s)s order by created_at", page, size, s=status)
    async with ctx.db.system() as db:
        for r in data["items"]:
            q = {"opportunity": "select title from opportunities where id = %(i)s", "company": "select name from organisations where id = %(i)s", "article": "select title from articles where id = %(i)s",
                 "message": "select body from messages where id = %(i)s", "group_post": "select body from group_posts where id = %(i)s", "event": "select title from events where id = %(i)s",
                 "rfq": "select title from rfqs where id = %(i)s and visibility = 'public'", "user": "select display_name from users where id = %(i)s"}.get(r["target_type"])
            r["about"] = await db.val(q, i=r["target_id"]) if q else None
    return data


class ResolveIn(In):
    status: Literal["investigating", "corrected", "no_action", "removed"]
    resolution: Reason


@router.post("/reports/{rid}")
async def resolve(rid: UUID, body: ResolveIn, ctx: User):
    await ctx.require_staff("corrections.handle", "reports.handle")
    r = await ctx.db.one("select * from user_reports where id = %(i)s for update", i=rid)
    if not r:
        raise not_found("This report")
    if body.status == "removed":
        await ctx.require_staff("reports.handle")
        async with ctx.db.system() as db:
            table = {"message": "messages", "group_post": "group_posts"}.get(r["target_type"])
            if table:
                await db.run(f"update {table} set removed_at = now() where id = %(i)s", i=r["target_id"])  # noqa: S608
            elif r["target_type"] == "company":
                await db.run("update company_profiles set published = false where organisation_id = %(i)s", i=r["target_id"])
            elif r["target_type"] == "event":
                await db.run("update events set status = 'cancelled' where id = %(i)s", i=r["target_id"])
            else:
                raise conflict("cannot_remove", "Change this record on its own page instead.")
    await ctx.db.update("user_reports", {"id": rid}, {"status": body.status, "resolution": body.resolution, "handled_by": ctx.uid, "resolved_at": None if body.status == "investigating" else datetime.now(UTC)}, "id")
    await ctx.audit("report.handled", target=("report", rid), changes={"status": [r["status"], body.status]}, reason=body.resolution)
    if body.status != "investigating" and r["reporter_id"]:
        await notify(ctx.db, r["reporter_id"], "account", "We looked at your report", body.resolution, email=False)
    return {"ok": True}

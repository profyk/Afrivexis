"""Finding, saving, matching and reviewing opportunities."""
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from .. import feed_personal
from ..config import settings
from ..context import Ctx, Public, User
from ..errors import ApiError, conflict, invalid, not_found
from ..forbidden import refuse
from ..kept import keep
from ..matching import company_facts, matches, score
from ..matching import details as match_details
from ..notify import notify, notify_org
from ..scam import caution, warnings
from ..search import CARD, CATEGORY, FIRST_TO_CLOSE, OPEN, OppFilters, find
from .common import In, Long, Page, Reason, Short, Size, Text, Url, entitlement, need_plan
from .media import shown
from .safety import report_made

router = APIRouter(prefix="/opportunities", tags=["opportunities"])
Pay = Literal["paid", "unpaid", "training", "volunteer"]
Stage = Literal["proposed", "funded", "approved", "active", "completed"]


@router.get("")
async def search(ctx: Public, f: Annotated[OppFilters, Query()], page: Page = 1, size: Size = 20):
    await ctx.feature("opportunities")
    return await find(ctx.db, f, page, size)


@router.get("/stats")
async def stats(ctx: Public, country: str | None = None):
    """Counts of what is really in the database, for the home page and market pulse."""
    return await keep(("stats", country), lambda: _count(ctx, country))


async def _count(ctx: Ctx, country: str | None) -> dict:
    live = OPEN + " and (%(c)s::text is null or o.country_code = %(c)s)"
    async with ctx.db.system() as db:  # counts of public records only
        out = await db.one(f"""select count(*) as open, count(*) filter (where o.status = 'verified_active') as verified, count(*) filter (where o.closes_at < now() + interval '7 days') as closing_7_days from opportunities o where {live}""", c=country)  # noqa: S608
        out |= {
            "by_sector": await db.all(f"select coalesce(p.id, s.id) as id, coalesce(p.name, s.name) as name, count(distinct o.id) as count from opportunities o join opportunity_sectors os on os.opportunity_id = o.id join sectors s on s.id = os.sector_id left join sectors p on p.id = s.parent_id where {live} group by 1, 2 order by 3 desc", c=country),  # noqa: S608
            "top_buyers": await db.all(f"select o.buyer_name as name, count(*) as count from opportunities o where {live} and o.category = 'procurement' group by 1 order by 2 desc, 1 limit 10", c=country),  # noqa: S608
            "sources": await db.all("select s.name, s.url, s.known_gaps, s.last_success_at, s.attribution, s.licence_url, case when s.confirm_again_on > current_date then s.confirmed_at end as confirmed_at from data_sources s where exists (select 1 from opportunities o where o.source_id = s.id and app.opp_public(o.status)) order by s.name"),
            "as_of": datetime.now(UTC),
        }
    return out


@router.get("/matches")
async def my_matches(org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    await need_plan(ctx, "matching", "Matches come with the Business plan.", org=org)
    return {"items": await matches(ctx.db, org), "note": "A match score is a fit with your profile, not a chance of winning."}


@router.get("/saved")
async def saved(ctx: User, org: UUID | None = None):
    if org:
        await ctx.require(org, "opps.team")
    return await ctx.db.all(
        f"""select sv.id as saved_id, sv.stage, sv.notes, sv.remind, sv.created_at as saved_at, {CARD} from saved_opportunities sv join opportunities o on o.id = sv.opportunity_id join data_sources s on s.id = o.source_id
            where sv.stage <> 'dismissed' and ((%(o)s::uuid is null and sv.organisation_id is null and sv.user_id = %(u)s) or sv.organisation_id = %(o)s) order by o.closes_at nulls last""", o=org, u=ctx.uid)  # noqa: S608


@router.get("/recommended")
async def recommended(ctx: User):
    """For a person without an organisation: their sectors, country and labels."""
    prof = await ctx.db.one("select country_code, labels from user_profiles where user_id = %(u)s", u=ctx.uid) or {}
    sectors = [r["sector_id"] for r in await ctx.db.all("select sector_id from user_sectors where user_id = %(u)s", u=ctx.uid)]
    work = bool({"job_seeker", "professional", "artisan", "student"} & set(prof.get("labels") or []))
    rows: list[dict] = []
    async with ctx.db.system() as db:  # public records only, minus what this person dismissed or saved
        for kinds in (["funding", "support_programme", "work"], ["procurement", "trade", "community_project"]):  # money, help and work come first
            if len(rows) < 12:
                rows += await db.all(
                    f"""select {CARD}, exists (select 1 from opportunity_sectors os join sectors x on x.id = os.sector_id where os.opportunity_id = o.id and (x.id = any(%(s)s) or x.parent_id = any(%(s)s))) as in_sector
                        from opportunities o join data_sources s on s.id = o.source_id where {OPEN} and o.category = any(%(k)s)
                          and (%(c)s::text is null or o.country_code = %(c)s) and (cardinality(%(s)s::uuid[]) = 0 or exists (select 1 from opportunity_sectors os join sectors x on x.id = os.sector_id where os.opportunity_id = o.id and (x.id = any(%(s)s) or x.parent_id = any(%(s)s))) or (%(w)s and o.category = 'work'))
                          and not exists (select 1 from saved_opportunities d where d.opportunity_id = o.id and d.user_id = %(u)s and d.organisation_id is null)
                        order by {FIRST_TO_CLOSE} limit %(n)s""", s=sectors, k=kinds, c=prof.get("country_code"), w=work, u=ctx.uid, n=12 - len(rows))  # noqa: S608
    for r in rows:
        r["why"] = [x for x in ["In one of your sectors" if r.pop("in_sector") else None, "In your country" if prof.get("country_code") == r["country_code"] else None] if x]
    return rows


# ---------- Saved searches ----------
class SearchIn(In):
    name: Short
    filters: OppFilters
    frequency: Literal["off", "instant", "daily", "weekly"] = "daily"
    organisation_id: UUID | None = None


@router.get("/searches")
async def searches(ctx: User, org: UUID | None = None):
    return await ctx.db.all("select id, name, filters, frequency, last_run_at from saved_searches where (%(o)s::uuid is null and organisation_id is null and user_id = %(u)s) or organisation_id = %(o)s order by created_at", o=org, u=ctx.uid)


@router.post("/searches", status_code=201)
async def add_search(body: SearchIn, ctx: User):
    org = body.organisation_id
    if org:
        await ctx.require(org, "opps.team")
    used = await ctx.db.val("select count(*) from saved_searches where (%(o)s::uuid is null and organisation_id is null and user_id = %(u)s) or organisation_id = %(o)s", o=org, u=ctx.uid)
    if used >= await entitlement(ctx.db, "saved_searches", org=org, user=None if org else ctx.uid):
        raise ApiError(402, "plan_limit", "You have used all the saved searches in your plan. Remove one to add another.")
    if body.frequency == "instant":
        await need_plan(ctx, "instant_alerts", "Instant alerts come with the Professional and Business plans. Daily alerts are free.", org=org)
    return await ctx.db.insert("saved_searches", user_id=ctx.uid, organisation_id=org, name=body.name, filters=body.filters.model_dump(mode="json", exclude_none=True), frequency=body.frequency)


class SearchEdit(In):
    name: Short | None = None
    frequency: Literal["off", "instant", "daily", "weekly"] | None = None


@router.patch("/searches/{sid}")
async def edit_search(sid: UUID, body: SearchEdit, ctx: User):
    if body.frequency == "instant":
        org = await ctx.db.val("select organisation_id from saved_searches where id = %(i)s", i=sid)
        await need_plan(ctx, "instant_alerts", "Instant alerts come with the Professional and Business plans. Daily alerts are free.", org=org)
    row = await ctx.db.update("saved_searches", {"id": sid}, body.model_dump(exclude_none=True), "id, name, filters, frequency")
    if not row:
        raise not_found("This saved search")
    return row


@router.delete("/searches/{sid}")
async def drop_search(sid: UUID, ctx: User):
    if not await ctx.db.run("delete from saved_searches where id = %(i)s", i=sid):
        raise not_found("This saved search")
    return {"ok": True}


# ---------- Members and organisations submit listings ----------
class RequirementIn(In):
    kind: Literal["registration", "certification", "experience", "turnover", "capacity", "document", "location", "other"]
    description: Text
    mandatory: bool = True


class DocumentIn(In):
    title: Short
    url: Url


class OppIn(In):
    category: CATEGORY
    type: Short
    title: Short
    description: Long = ""
    buyer_name: Short
    country_code: str
    region_id: UUID | None = None
    location: str | None = None
    procurement_class: Literal["goods", "works", "services"] | None = None
    published_on: date | None = None
    closes_at: datetime | None = None
    timezone: str = "Africa/Johannesburg"
    value_min: float | None = None
    value_max: float | None = None
    currency: str | None = None
    eligibility: Long | None = None
    submission_method: str | None = None
    submission_instructions: Long | None = None
    contact_details: str | None = None
    pay: Pay | None = None
    pay_note: str | None = None
    stage: Stage | None = None
    source_id: UUID
    source_url: Url
    source_reference: str | None = None
    confidence: Literal["high", "medium", "low", "unknown"] = "unknown"
    accepts_applications: bool = False
    for_groups: list[Literal["youth", "women", "first_business", "township_rural", "disabled_people"]] = []
    sectors: list[UUID] = []
    requirements: list[RequirementIn] = []
    documents: list[DocumentIn] = []


class SubmitIn(OppIn):
    source_id: UUID | None = None  # type: ignore[assignment]
    source_url: Url | None = None  # type: ignore[assignment]
    buyer_name: Short | None = None  # type: ignore[assignment]
    organisation_id: UUID
    own_offer: bool = False


def _columns(body: OppIn) -> dict[str, Any]:
    v = body.model_dump(exclude={"sectors", "requirements", "documents", "pay", "pay_note", "stage", "organisation_id"})
    if body.closes_at and body.closes_at.tzinfo is None:
        raise invalid("closes_at", "Include the time zone for the closing time.")
    if (body.value_min or body.value_max) and not body.currency:
        raise invalid("currency", "Choose a currency for the value.")
    if body.category == "work" and not body.pay:
        raise invalid("pay", "Say whether this is paid, unpaid, training or volunteer work.")
    if body.category == "community_project" and not body.stage:
        raise invalid("stage", "Say whether the project is proposed, funded, approved, active or completed.")
    v["details"] = {k: x for k, x in {"pay": body.pay, "pay_note": body.pay_note, "stage": body.stage}.items() if x}
    return v


async def _children(ctx: Ctx, oid: UUID, body: OppIn, replace: bool = False) -> None:
    if replace:
        for t in ("opportunity_sectors", "opportunity_requirements", "opportunity_documents"):
            await ctx.db.run(f"delete from {t} where opportunity_id = %(o)s", o=oid)  # noqa: S608
    await ctx.db.run("insert into opportunity_sectors select %(o)s, id from sectors where id = any(%(s)s)", o=oid, s=body.sectors)
    for i, r in enumerate(body.requirements):
        await ctx.db.run("insert into opportunity_requirements (opportunity_id, kind, description, mandatory, sort) values (%(o)s, %(k)s, %(d)s, %(m)s, %(s)s)", o=oid, k=r.kind, d=r.description, m=r.mandatory, s=i)
    for d in {d.url: d for d in body.documents}.values():
        await ctx.db.run("insert into opportunity_documents (opportunity_id, title, url) values (%(o)s, %(t)s, %(u)s)", o=oid, t=d.title, u=d.url)


async def _own_offer(ctx: Ctx, body: SubmitIn) -> None:
    """A merchant's own offer needs no notice elsewhere. A government body always links to its official notice."""
    o = await ctx.db.one("select o.name, o.institution_type, c.slug from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s", o=body.organisation_id)
    assert o
    if not body.own_offer:
        if not body.source_url:
            raise invalid("source_url", "Link to the original notice, or say that this is your own offer.")
        if not body.buyer_name:
            raise invalid("buyer_name", "Say which organisation offers it.")
        return
    refuse("title", body.title)  # an official notice may name these things, a merchant's own offer may not
    refuse("description", body.description)
    if o["institution_type"] == "government":
        raise invalid("source_url", "A public body links to its official notice, so people can check it there.")
    if not (body.accepts_applications or body.submission_instructions or body.contact_details):
        raise invalid("submission_instructions", "Say how people can answer you, or let them answer here.")
    body.buyer_name, body.source_url = o["name"], f"{settings().web_url}/companies/{o['slug']}"


@router.post("/submit", status_code=201)
async def submit(body: SubmitIn, ctx: User):
    await ctx.require(body.organisation_id, "opps.submit")
    await ctx.limit("opp_submit", 20, 86400)
    await _own_offer(ctx, body)
    vals = _columns(body)
    vals["source_id"] = await ctx.db.val("select id from data_sources where code = 'member'")
    row = await ctx.db.insert("opportunities", "id, ref, status", **vals, status="under_review", submitted_by_org=body.organisation_id, created_by=ctx.uid)
    await _children(ctx, row["id"], body)
    await ctx.audit("opportunity.submitted", org=body.organisation_id, target=("opportunity", row["id"]))
    return row


@router.get("/submitted")
async def submitted(org: UUID, ctx: User):
    await ctx.require(org, "opps.submit")
    return await ctx.db.all("select o.id, o.ref, o.title, o.category, app.effective_status(o.status, o.closes_at) as status, o.closes_at, o.accepts_applications, (select count(*) from applications a where a.opportunity_id = o.id and a.status <> 'withdrawn') as applications from opportunities o where submitted_by_org = %(o)s order by o.created_at desc", o=org)


async def _posted(ctx: Ctx, oid: UUID) -> dict[str, Any]:
    o = await ctx.db.one("select id, ref, title, status, closes_at, submitted_by_org, official from opportunities where id = %(i)s", i=oid)
    if not o or not o["submitted_by_org"] or o["official"] or not await ctx.can(o["submitted_by_org"], "opps.submit"):
        raise not_found("This post")
    return o


@router.put("/submitted/{oid}")
async def change_submitted(oid: UUID, body: SubmitIn, ctx: User):
    """The merchant corrects its post. It leaves the public list until a person has looked again."""
    o = await _posted(ctx, oid)
    if o["submitted_by_org"] != body.organisation_id:
        raise not_found("This post")
    if o["status"] in ("cancelled", "suspended", "archived"):
        raise conflict("not_open", "This post is closed. Post it again instead.")
    await _own_offer(ctx, body)
    vals = _columns(body)
    vals.pop("source_id")
    async with ctx.db.system() as db:
        await db.val("select set_config('app.note', 'Changed by the merchant', true)")
        await db.update("opportunities", {"id": oid}, vals | {"status": "under_review", "verified_at": None, "verified_by": None}, "id")
        await _children(ctx, oid, body, replace=True)
    await ctx.audit("opportunity.resubmitted", org=body.organisation_id, target=("opportunity", oid))
    return {"id": oid, "status": "under_review"}


@router.post("/submitted/{oid}/close")
async def close_submitted(oid: UUID, ctx: User):
    o = await _posted(ctx, oid)
    if o["status"] not in ("draft", "under_review", "verified_active", "unverified_lead", "upcoming"):
        raise conflict("not_open", "This post is already closed.")
    async with ctx.db.system() as db:
        await db.val("select set_config('app.note', 'Closed by the merchant', true)")
        await db.update("opportunities", {"id": oid}, {"status": "cancelled"}, "id")
        watchers = await db.all("select user_id from saved_opportunities where opportunity_id = %(i)s and stage not in ('dismissed','not_won','withdrawn') union select user_id from applications where opportunity_id = %(i)s and status not in ('withdrawn','not_selected')", i=oid)
    for w in watchers:
        await notify(ctx.db, w["user_id"], "opportunity_changes", f"{o['ref']} was closed", o["title"], f"/opportunities/{oid}", f"opp:{oid}:cancelled:{date.today()}")
    await ctx.audit("opportunity.closed_by_merchant", org=o["submitted_by_org"], target=("opportunity", oid))
    return {"ok": True}


# ---------- One opportunity ----------
@router.get("/{oid}")
async def get(oid: str, ctx: Public):
    ref = oid.upper().startswith("AFX-")
    try:
        key = oid.upper() if ref else UUID(oid)
    except ValueError as e:
        raise not_found("This opportunity") from e
    db = ctx.db
    o = await db.one(
        f"""select o.*, app.effective_status(o.status, o.closes_at) as status, s.name as source_name, s.url as source_home, s.attribution, s.licence_url, s.known_gaps, g.name as submitted_by
            from opportunities o join data_sources s on s.id = o.source_id left join organisations g on g.id = o.submitted_by_org where o.{'ref' if ref else 'id'} = %(k)s""", k=key)  # noqa: S608
    if not o:
        raise not_found("This opportunity")
    for private in ("search", "created_by", "verified_by"):
        o.pop(private, None)
    i = o["id"]
    o["warnings"] = await warnings(db, o["title"], o["description"])
    o["caution"] = await caution(db, o["submitted_by_org"]) if o["submitted_by_org"] else None
    async with db.system():  # who posted it, with a link only when that merchant's page is public
        o["poster"] = await db.one("select g.name, g.kind, g.verification_level, g.institution_status, case when c.published and g.status = 'active' then c.slug end as slug from organisations g join company_profiles c on c.organisation_id = g.id where g.id = %(g)s", g=o["submitted_by_org"]) if o["submitted_by_org"] else None
    o["sectors"] = await db.all("select s.id, s.name, s.code from opportunity_sectors os join sectors s on s.id = os.sector_id where opportunity_id = %(i)s", i=i)
    o["requirements"] = await db.all("select kind, description, mandatory from opportunity_requirements where opportunity_id = %(i)s order by sort", i=i)
    o["documents"] = await db.all("select title, url, published_at from opportunity_documents where opportunity_id = %(i)s order by title", i=i)
    o["awards"] = await db.all("select winner_name, amount, currency, awarded_on, notice_url from awards where opportunity_id = %(i)s order by awarded_on", i=i)
    o["history"] = await db.all("select from_status, to_status, note, created_at from opportunity_history where opportunity_id = %(i)s and app.opp_public(to_status) order by id desc limit 20", i=i)
    o["media"] = await shown(ctx, "opportunity", i)
    if ctx.maybe_user:
        o["saved"] = await db.all("select id, organisation_id, stage, notes, remind from saved_opportunities where opportunity_id = %(i)s and (user_id = %(u)s or organisation_id is not null)", i=i, u=ctx.uid)
        o["applied"] = await db.val("select status from applications where opportunity_id = %(i)s and user_id = %(u)s", i=i, u=ctx.uid)
    return o


@router.get("/{oid}/match")
async def one_match(oid: UUID, org: UUID, ctx: User):
    await ctx.require(org, "org.read")
    o = await ctx.db.one("select id, title, description, country_code from opportunities where id = %(i)s", i=oid)
    if not o:
        raise not_found("This opportunity")
    s, r = await match_details(ctx.db, [oid])
    return score(await company_facts(ctx.db, org), o, s[oid], r[oid], date.today())


class SaveIn(In):
    organisation_id: UUID | None = None
    stage: Literal["saved", "preparing", "submitted", "won", "not_won", "withdrawn", "dismissed"] = "saved"
    notes: str | None = None
    remind: bool = True


@router.put("/{oid}/save")
async def save(oid: UUID, body: SaveIn, ctx: User):
    org = body.organisation_id
    if org:
        await ctx.require(org, "opps.team")
    if not await ctx.db.val("select app.opp_visible(%(i)s)", i=oid):
        raise not_found("This opportunity")
    target = "(organisation_id, opportunity_id) where organisation_id is not null" if org else "(user_id, opportunity_id) where organisation_id is null"
    out = await ctx.db.one(
        f"""insert into saved_opportunities (user_id, organisation_id, opportunity_id, stage, notes, remind) values (%(u)s, %(o)s, %(i)s, %(s)s, %(n)s, %(r)s)
            on conflict {target} do update set stage = excluded.stage, notes = excluded.notes, remind = excluded.remind returning id, organisation_id, stage, notes, remind""",  # noqa: S608
        u=ctx.uid, o=org, i=oid, s=body.stage, n=body.notes, r=body.remind)
    if not org:
        await feed_personal.did(ctx.db, ctx.uid, "opportunity", oid, "unsaved" if body.stage == "dismissed" else "saved")
    return out


@router.delete("/{oid}/save")
async def unsave(oid: UUID, ctx: User, org: UUID | None = None):
    await ctx.db.run("delete from saved_opportunities where opportunity_id = %(i)s and ((%(o)s::uuid is null and organisation_id is null and user_id = %(u)s) or organisation_id = %(o)s)", i=oid, o=org, u=ctx.uid)
    if not org:
        await feed_personal.did(ctx.db, ctx.uid, "opportunity", oid, "unsaved")
    return {"ok": True}


# ---------- Applications to work and programmes hosted here ----------
class ApplyIn(In):
    message: Text
    share_skills_profile: bool = False


@router.post("/{oid}/apply", status_code=201)
async def apply(oid: UUID, body: ApplyIn, ctx: User):
    await ctx.limit("apply", 30, 86400)
    o = await ctx.db.one("select id, title, submitted_by_org from opportunities where id = %(i)s and accepts_applications and submitted_by_org is not null and status in ('verified_active','unverified_lead') and (closes_at is null or closes_at > now())", i=oid)
    if not o:
        raise conflict("not_open", "This listing does not take applications here. Use the link to the original notice.")
    if await ctx.db.val("select 1 from applications where opportunity_id = %(i)s and user_id = %(u)s", i=oid, u=ctx.uid):
        raise conflict("already_applied", "You have already applied.")
    row = await ctx.db.insert("applications", "id, status", opportunity_id=oid, user_id=ctx.uid, **body.model_dump())
    await notify_org(ctx.db, o["submitted_by_org"], "opps.submit", "work", f"New application: {o['title']}", link=f"/orgs/{o['submitted_by_org']}/listings")
    return row


@router.delete("/{oid}/apply")
async def withdraw(oid: UUID, ctx: User):
    if not await ctx.db.run("update applications set status = 'withdrawn' where opportunity_id = %(i)s and user_id = %(u)s and status not in ('withdrawn','offered')", i=oid, u=ctx.uid):
        raise not_found("This application")
    return {"ok": True}


@router.get("/{oid}/applications")
async def applications(oid: UUID, ctx: User):
    org = await ctx.db.val("select submitted_by_org from opportunities where id = %(i)s", i=oid)
    await ctx.require(org, "opps.submit")
    rows = await ctx.db.all("select a.id, a.user_id, a.message, a.status, a.share_skills_profile, a.created_at from applications a where a.opportunity_id = %(i)s and a.status <> 'withdrawn' order by a.created_at", i=oid)
    async with ctx.db.system() as db:
        for r in rows:
            r["name"] = await db.val("select display_name from users where id = %(u)s", u=r["user_id"])
            # The applicant chose, on this application, whether to share their skills profile.
            if r["share_skills_profile"]:
                r["skills"] = await db.one("select headline, summary, skills from skills_profiles where user_id = %(u)s and visibility <> 'private'", u=r["user_id"])
                r["entries"] = await db.all("select kind, title, organisation, started_on, ended_on, description, url, verification_status from skills_entries where user_id = %(u)s order by kind, started_on desc nulls last", u=r["user_id"]) if r["skills"] else []
    return rows


class AppStatus(In):
    status: Literal["viewed", "shortlisted", "offered", "not_selected"]


@router.patch("/{oid}/applications/{aid}")
async def decide_application(oid: UUID, aid: UUID, body: AppStatus, ctx: User):
    o = await ctx.db.one("select title, submitted_by_org from opportunities where id = %(i)s", i=oid)
    await ctx.require(o["submitted_by_org"] if o else None, "opps.submit")
    row = await ctx.db.one("update applications set status = %(s)s where id = %(a)s and opportunity_id = %(i)s and status <> 'withdrawn' returning user_id", s=body.status, a=aid, i=oid)
    if not row or not o:
        raise not_found("This application")
    if body.status != "viewed":
        await notify(ctx.db, row["user_id"], "work", f"Update on your application: {o['title']}", f"Status: {body.status.replace('_', ' ')}", f"/opportunities/{oid}")
    return {"ok": True}


# ---------- Reporting a problem (any record) ----------
report_router = APIRouter(prefix="/reports", tags=["reports"])


class ReportIn(In):
    target_type: Literal["opportunity", "company", "article", "rfq", "message", "user", "event", "group_post", "assistant_answer", "story", "media", "showcase", "client_invoice", "headline"]
    target_id: UUID
    reason: Literal["outdated", "inaccurate", "scam", "abuse", "spam", "copyright", "privacy", "other"]
    details: Reason | None = None


@report_router.post("", status_code=201)
async def report(body: ReportIn, ctx: User):
    await ctx.limit("report", 20, 86400)
    row = await ctx.db.insert("user_reports", reporter_id=ctx.uid, **body.model_dump())
    await report_made(ctx, row["id"], body.target_type, body.target_id, body.reason)
    await ctx.audit("report.made", target=(body.target_type, body.target_id))
    return row


@report_router.get("/mine")
async def my_reports(ctx: User):
    return await ctx.db.all("select id, target_type, target_id, reason, status, resolution, created_at, resolved_at from user_reports where reporter_id = %(u)s order by created_at desc limit 50", u=ctx.uid)

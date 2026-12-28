"""The register of sources: which websites we publish from, who confirmed them, and what we show from each."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import StringConstraints

from ..context import Public, User
from ..db import Db
from ..errors import conflict, forbidden, invalid, not_found
from ..sources import OWNER_OF, confirm_again, only_confirmed
from .common import In, Page, Reason, Size, Url

router = APIRouter(tags=["sources"])
desk = APIRouter(prefix="/research/register", tags=["research desk"])
Host = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^(https?://)?[A-Za-z0-9.-]+\.[A-Za-z0-9-]+(/.*)?$", max_length=300)]
DUE = "(s.state = 'confirmed' and s.confirm_again_on <= current_date)"
STATE = f"case when {DUE} then 'due' else coalesce(s.state, 'unknown') end as state"


@router.get("/sources")
async def confirmed_sources(ctx: Public):
    """For everybody: the sources a person confirmed, and what each one is used for."""
    async with ctx.db.system() as db:
        return await db.all(f"""select s.name, s.url, s.authority_type, s.country_code, s.licence, s.licence_url, s.attribution, s.known_gaps, s.confirmed_at,
                coalesce((select array_agg(distinct c.kind) from (select kind, app.url_host(url) as host from cited_sources where live) c where (select source_id from ({OWNER_OF.format(host="c.host")}) x) = s.id), '{{}}') as kinds
            from data_sources s where not s.inside and s.state = 'confirmed' and s.confirm_again_on > current_date order by s.name""")  # noqa: S608


@desk.get("")
async def register(ctx: User):
    await ctx.require_staff("sources.edit", "sources.confirm")
    async with ctx.db.system() as db:
        hosts = await db.all(f"""select h.*, s.id as source_id, {STATE} from (select app.url_host(url) as host, count(*) as items, count(*) filter (where live) as live, array_agg(distinct kind) as kinds, count(*) filter (where live and again_on <= current_date) as late
                from cited_sources group by 1) h left join lateral ({OWNER_OF.format(host="h.host")}) o on true left join data_sources s on s.id = o.source_id where h.host is not null order by h.live desc, h.items desc, h.host""")  # noqa: S608
        sources = await db.all(f"""select s.id, s.code, s.name, s.url, s.authority_type, s.country_code, s.data_categories, s.access_method, s.licence, s.licence_url, s.attribution, s.permission_status, s.reliability, s.known_gaps, s.notes, s.data_owner,
                s.importer, s.import_enabled, s.last_success_at, s.last_failure_at, case when {DUE} then 'due' else s.state end as state, s.confirmed_at, s.confirm_again_on, u.display_name as confirmed_by, a.display_name as added_by, s.added_by = %(u)s as mine,
                array(select host from source_sites x where x.source_id = s.id order by host) as sites
            from data_sources s left join users u on u.id = s.confirmed_by left join users a on a.id = s.added_by where not s.inside order by (s.state = 'waiting') desc, {DUE} desc, s.name""", u=ctx.uid)  # noqa: S608
        for s in sources:
            of = [h for h in hosts if h["source_id"] == s["id"]]
            s |= {"live": sum(h["live"] for h in of), "items": sum(h["items"] for h in of), "kinds": sorted({k for h in of for k in h["kinds"]})}
        unknown = [h for h in hosts if h["source_id"] is None]
        return {"sources": sources, "unknown": unknown, "only_confirmed": await only_confirmed(db), "can_confirm": await ctx.staff_can("sources.confirm"), "can_edit": await ctx.staff_can("sources.edit"),
                "numbers": {"confirmed": sum(s["state"] == "confirmed" for s in sources), "waiting": sum(s["state"] == "waiting" for s in sources), "due": sum(s["state"] == "due" for s in sources), "refused": sum(s["state"] == "refused" for s in sources),
                            "live": sum(h["live"] for h in hosts), "live_confirmed": sum(h["live"] for h in hosts if h["state"] == "confirmed"), "late": sum(h["late"] for h in hosts)}}


@desk.get("/items")
async def items(ctx: User, host: str | None = None, source: UUID | None = None, late: bool = False, page: Page = 1, size: Size = 30):
    """What we show from one website or one source, or everything that must be read again."""
    await ctx.require_staff("sources.edit", "sources.confirm")
    async with ctx.db.system() as db:
        return await db.page(f"""select c.*, s.name as source, {STATE}, count(*) over() as total_
            from (select *, app.url_host(url) as host from cited_sources) c left join lateral ({OWNER_OF.format(host="c.host")}) o on true left join data_sources s on s.id = o.source_id
            where (%(h)s::text is null or c.host = %(h)s) and (%(s)s::uuid is null or s.id = %(s)s) and (not %(l)s or (c.live and c.again_on <= current_date))
            order by c.live desc, c.again_on nulls last, c.kind, c.title, c.item""", page, size, h=host, s=source, l=late)  # noqa: S608


@desk.get("/{sid}/checks")
async def checks(sid: UUID, ctx: User):
    await ctx.require_staff("sources.edit", "sources.confirm")
    async with ctx.db.system() as db:
        return await db.all("select c.id, c.decision, c.evidence_url, c.note, c.created_at, u.display_name as by from source_checks c left join users u on u.id = c.checked_by where c.source_id = %(s)s order by c.created_at desc limit 50", s=sid)


async def _source(db: Db, sid: UUID) -> dict[str, Any]:
    s = await db.one("select * from data_sources where id = %(i)s and not inside for update", i=sid)
    if not s:
        raise not_found("This source")
    return s


class SiteIn(In):
    host: Host


@desk.post("/{sid}/sites", status_code=201)
async def add_site(sid: UUID, body: SiteIn, ctx: User):
    """Another website of the same source. The source must then be confirmed again."""
    await ctx.require_staff("sources.edit")
    async with ctx.db.system() as db:
        s = await _source(db, sid)
        host = await db.val("select app.url_host(%(u)s)", u=body.host if "://" in body.host else f"https://{body.host}")
        if not host or await db.val("select 1 from source_sites where host = %(h)s", h=host):
            raise invalid("host", "This website already belongs to a source.")
        await db.run("insert into source_sites (host, source_id) values (%(h)s, %(s)s)", h=host, s=sid)
        await confirm_again(db, ctx.uid, s, f"The website {host} was added.")
    await ctx.audit("source.site_added", target=("source", sid), changes={"host": [None, host]})
    return {"host": host}


@desk.delete("/{sid}/sites/{host}")
async def remove_site(sid: UUID, host: str, ctx: User):
    await ctx.require_staff("sources.edit")
    async with ctx.db.system() as db:
        if not await db.run("delete from source_sites where source_id = %(s)s and host = %(h)s", s=sid, h=host):
            raise not_found("This website")
    await ctx.audit("source.site_removed", target=("source", sid), changes={"host": [host, None]})
    return {"ok": True}


class DecideIn(In):
    decision: Literal["confirmed", "refused"]
    official: bool = False      # opened the website, and it belongs to this body
    terms_read: bool = False    # read what its terms allow, and recorded it
    compared: bool = False      # compared something we show with the original
    evidence_url: Url | None = None
    months: Literal[3, 6, 12] = 6
    hold: bool = False          # with a refusal: take its open opportunities off the website until a person looks
    note: Reason


@desk.post("/{sid}/decide")
async def decide(sid: UUID, body: DecideIn, ctx: User):
    await ctx.require_staff("sources.confirm")
    ctx.require_recent_sign_in()
    held, alone = 0, False
    async with ctx.db.system() as db:
        s = await _source(db, sid)
        if body.decision == "confirmed":
            if not (body.official and body.terms_read and body.compared):
                raise conflict("checks_missing", "Confirm all three checks first.")
            if not body.evidence_url:
                raise invalid("evidence_url", "Add the page that shows who runs this website.")
            if s["permission_status"] in ("to_review", "not_allowed"):
                raise conflict("terms_missing", "First record what its terms allow, under Edit.")
            if not await db.val("select 1 from source_sites where source_id = %(i)s", i=sid):
                raise conflict("no_website", "Add its website first.")
            if s["added_by"] and str(s["added_by"]) == str(ctx.uid) and await db.val("select enabled from feature_flags where key = 'second_person_review'"):
                # A second person, as soon as there is one. Until then the record says that one person did both.
                alone = not await db.val("""select 1 from staff_roles r join role_permissions p on p.role_code = r.role_code and p.permission_code = 'sources.confirm' join users u on u.id = r.user_id and u.status = 'active'
                    where r.ended_at is null and r.user_id <> %(u)s limit 1""", u=ctx.uid)
                if not alone:
                    raise forbidden("Someone else must confirm a source you added.")
            await db.run("update data_sources set state = 'confirmed', confirmed_at = %(n)s, confirmed_by = %(u)s, confirm_again_on = %(d)s, last_reviewed_on = current_date where id = %(i)s",
                         n=datetime.now(UTC), u=ctx.uid, d=date.today() + timedelta(days=round(body.months * 30.44)), i=sid)
        else:
            await db.run("update data_sources set state = 'refused', confirmed_at = null, confirmed_by = null, confirm_again_on = null, import_enabled = false where id = %(i)s", i=sid)
            if body.hold:
                await db.val("select set_config('app.note', %(n)s, true)", n="We no longer trust the source of this notice.")
                held = await db.run(f"update opportunities o set status = 'under_review' where app.opp_public(o.status) and (o.source_id = %(i)s or (select source_id from ({OWNER_OF.format(host='app.url_host(o.source_url)')}) x) = %(i)s)", i=sid)  # noqa: S608
        await db.run("insert into source_checks (source_id, decision, evidence_url, note, checked_by) values (%(i)s, %(d)s, %(e)s, %(n)s, %(u)s)", i=sid, d=body.decision, e=body.evidence_url, n=body.note[:1900] + (" (Added and confirmed by the same person, because nobody else could.)" if alone else ""), u=ctx.uid)
    await ctx.audit(f"source.{body.decision}", target=("source", sid), changes={"state": [s["state"], body.decision]}, reason=body.note)
    return {"ok": True, "held": held}


class RuleIn(In):
    only_confirmed: bool
    note: Reason


@desk.put("/rule")
async def set_rule(body: RuleIn, ctx: User):
    await ctx.require_staff("sources.confirm")
    ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        old = await only_confirmed(db)
        await db.run("update system_settings set value = jsonb_build_object('only_confirmed', %(v)s::boolean), updated_by = %(u)s, updated_at = now() where key = 'source_rule'", v=body.only_confirmed, u=ctx.uid)
    await ctx.audit("source.rule", target=("setting", "source_rule"), changes={"only_confirmed": [old, body.only_confirmed]}, reason=body.note)
    return {"ok": True}

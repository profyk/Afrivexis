"""Reference data the apps need at start-up."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from ..africa import REGION_OF
from ..config import settings
from ..context import Public
from ..notify import CATEGORIES

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("")
async def meta(ctx: Public):
    db = ctx.db
    s = settings()
    return {
        "countries": [{**c, "region": REGION_OF.get(c["code"])} for c in await db.all("select code, name, currency, timezone, languages, authorities, status, coverage_note from country_config where continent = 'Africa' order by name")],
        "seller_countries": await db.all("select code, name, continent from country_config where may_sell order by name") if await ctx.on("international_sellers") else [],
        "regions": await db.all("select id, country_code, code, name from country_regions order by name"),
        "sectors": await db.all("select id, code, name, parent_id, featured, intro, area, check_first from sectors where status = 'active' order by parent_id nulls first, sort"),
        "sector_fields": await db.all("select id, sector_id, key, label, help, kind, unit, options, filterable, register_name, register_url from sector_fields where active order by sort"),
        "org_roles": await db.all("select code, name, description from roles where scope = 'organisation' order by sort"),
        "features": {r["key"]: r["enabled"] or (r["staff_preview"] and ctx.staff) for r in await db.all("select key, enabled, staff_preview from feature_flags")},
        "legal_versions": await _legal(ctx),
        "notification_categories": CATEGORIES,
        "pictures": s.pictures_enabled, "videos": {"enabled": s.videos_enabled, "max_minutes": s.mux_max_minutes}, "uploads": {"enabled": s.uploads_enabled, "max_mb": s.max_upload_mb},
        "assistant_writes_answers": bool(s.anthropic_api_key),
    }


async def _legal(ctx: Public):
    async with ctx.db.system() as db:
        return await db.val("select value from system_settings where key = 'legal_versions'")


@router.get("/plans")
async def plans(ctx: Public):
    """Uploading videos is left out while no video service is connected, so nobody is promised it."""
    return await ctx.db.all(
        """select p.*, coalesce(json_agg(json_build_object('key', e.key, 'value', e.value, 'label', e.label) order by e.label) filter (where e.key is not null), '[]') as entitlements
           from subscription_plans p left join plan_entitlements e on e.plan_code = p.code and (e.key <> 'video_uploads' or %(v)s) group by p.code order by p.sort""", v=settings().videos_enabled)


PER_PART = 5000
FLAG = {"products": "companies", "farmers": "farming"}  # lists whose feature has another name
LISTED = {
    "opportunities": "select '/opportunities/' || id as path, greatest(updated_at, last_checked_at) as changed, created_at as made, id as tie from opportunities where status in ('verified_active','unverified_lead','upcoming') and coalesce(closes_at, 'infinity') > now()",
    "companies": "select '/companies/' || slug as path, null::timestamptz as changed, slug as made, slug as tie from public_companies",
    "products": "select '/products/' || id as path, updated_at as changed, updated_at as made, id::text as tie from public_products",
    "transport": "select '/transport/' || id as path, updated_at as changed, updated_at as made, id::text as tie from public_transport",
    "extractives": "select '/mining-oil-gas/' || id as path, updated_at as changed, updated_at as made, id::text as tie from public_extractives",
    "farmers": "select '/farmers/' || id as path, updated_at as changed, updated_at as made, id::text as tie from public_produce",
    "minerals": "select '/minerals/' || slug as path, updated_at as changed, updated_at as made, slug as tie from minerals where active",
    "credit": "select '/credit/people/' || slug as path, shown_at as changed, shown_at as made, slug as tie from credit_honours where status = 'shown'",
    "stories": "select '/news/' || s.slug as path, s.published_at as changed, s.published_at as made, s.id::text as tie from stories s join organisations o on o.id = s.organisation_id and o.status = 'active' where s.status = 'live'",
    "showcases": "select '/work/' || s.slug as path, s.published_at as changed, s.published_at as made, s.id::text as tie from showcases s join organisations o on o.id = s.organisation_id and o.status = 'active' where s.status = 'live'",
    "content": "select case kind when 'lesson' then '/learn/' when 'guide' then '/guides/' when 'help' then '/help/' when 'legal' then '/legal/' end || slug as path, published_at as changed, published_at as made, id::text as tie from articles where status = 'published' and access = 'public' and kind in ('lesson','guide','help','legal')",
}


@router.get("/sitemap")
async def sitemap(ctx: Public):
    """How many files the sitemap needs for each kind of page."""
    out = {}
    for kind, sql in LISTED.items():
        open_ = kind == "content" or await ctx.on(FLAG.get(kind, kind))
        async with ctx.db.system() as db:  # each list names its own public condition
            out[kind] = -(-(await db.val(f"select count(*) from ({sql}) x")) // PER_PART) if open_ else 0  # noqa: S608
    return out


@router.get("/sitemap/{kind}")
async def sitemap_part(kind: Literal["opportunities", "companies", "products", "transport", "farmers", "minerals", "credit", "extractives", "content", "stories", "showcases"], ctx: Public, part: Annotated[int, Query(ge=1, le=10000)] = 1):
    if kind != "content":
        await ctx.feature(FLAG.get(kind, kind))
    async with ctx.db.system() as db:
        return await db.all(f"select path, changed from ({LISTED[kind]}) x order by made, tie limit {PER_PART} offset %(o)s", o=(part - 1) * PER_PART)  # noqa: S608


@router.get("/pricing")
async def pricing(ctx: Public):
    """The plans with the rules around them: free months on a yearly plan, the founding places left and one-off services."""
    async with ctx.db.system() as db:
        rules = await db.val("select value from system_settings where key = 'pricing'") or {}
        taken = await db.val("select count(*) from subscriptions where founding_number is not null") or 0
    return {"plans": await plans(ctx), "yearly_months_free": rules.get("yearly_months_free", 0), "vat": rules.get("vat", "undecided"), "founding": {"limit": rules.get("founding_limit", 0), "left": max(rules.get("founding_limit", 0) - taken, 0)},
            "services": await ctx.db.all("select code, name, description, price_minor, currency from service_fees where is_public order by name")}


@router.get("/offices")
async def offices(ctx: Public):
    return await ctx.db.all("select id, name, region, country_code, city, address, email, phone, hours, timezone, covers from offices where is_public and status = 'open' order by region, name")


@router.get("/partners")
async def partners(ctx: Public):
    return await ctx.db.all("select * from public_partners order by name")


@router.get("/sponsored/{placement}")
async def sponsored(placement: str, ctx: Public):
    if not await ctx.db.val("select enabled from feature_flags where key = 'sponsorship'"):
        return []
    async with ctx.db.system() as db:
        return await db.all(
            """select s.id, s.title, s.body, s.url, o.name as sponsor from sponsored_placements s join organisations o on o.id = s.organisation_id and o.status = 'active'
               where s.placement = %(p)s and s.status = 'approved' and current_date between s.starts_on and s.ends_on order by random() limit 1""", p=placement)

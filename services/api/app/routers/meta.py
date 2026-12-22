"""Reference data the apps need at start-up."""
from fastapi import APIRouter

from ..config import settings
from ..context import Public
from ..notify import CATEGORIES

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("")
async def meta(ctx: Public):
    db = ctx.db
    s = settings()
    return {
        "countries": await db.all("select code, name, currency, timezone, languages, authorities, status, coverage_note from country_config order by status = 'active' desc, name"),
        "regions": await db.all("select id, country_code, code, name from country_regions order by name"),
        "sectors": await db.all("select id, code, name, parent_id, featured, intro from sectors where status = 'active' order by parent_id nulls first, sort"),
        "sector_fields": await db.all("select id, sector_id, key, label, help, kind, unit, options, filterable from sector_fields where active order by sort"),
        "org_roles": await db.all("select code, name, description from roles where scope = 'organisation' order by sort"),
        "features": {r["key"]: r["enabled"] or (r["staff_preview"] and ctx.staff) for r in await db.all("select key, enabled, staff_preview from feature_flags")},
        "legal_versions": await _legal(ctx),
        "notification_categories": CATEGORIES,
        "uploads": {"enabled": s.uploads_enabled, "max_mb": s.max_upload_mb},
        "assistant_writes_answers": bool(s.anthropic_api_key),
    }


async def _legal(ctx: Public):
    async with ctx.db.system() as db:
        return await db.val("select value from system_settings where key = 'legal_versions'")


@router.get("/plans")
async def plans(ctx: Public):
    return await ctx.db.all(
        """select p.*, coalesce(json_agg(json_build_object('key', e.key, 'value', e.value, 'label', e.label) order by e.label) filter (where e.key is not null), '[]') as entitlements
           from subscription_plans p left join plan_entitlements e on e.plan_code = p.code group by p.code order by p.sort""")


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
            """select s.id, s.title, s.body, s.url, o.name as sponsor from sponsored_placements s join organisations o on o.id = s.organisation_id
               where s.placement = %(p)s and s.status = 'approved' and current_date between s.starts_on and s.ends_on order by random() limit 1""", p=placement)

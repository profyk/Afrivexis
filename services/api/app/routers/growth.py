"""Country growth figures and market overviews."""
from typing import Any

from fastapi import APIRouter

from ..africa import REGION_OF
from ..context import Ctx, Public
from ..errors import not_found
from ..kept import keep

router = APIRouter(tags=["growth"])


@router.get("/growth/countries/{code}")
async def country(code: str, ctx: Public):
    await ctx.feature("country_figures")
    c = await ctx.db.one("select code, name, currency, languages, authorities, status, coverage_note from country_config where code = %(c)s and continent = 'Africa'", c=code.upper())
    if not c:
        raise not_found("This country")
    rows = await ctx.db.all("select code, name, unit, year, value, source, url, retrieved_at from country_indicators where country_code = %(c)s order by code, year", c=c["code"])
    series: dict[str, dict[str, Any]] = {}
    for r in rows:
        s = series.setdefault(r["code"], {k: r[k] for k in ("code", "name", "unit", "source", "url", "retrieved_at")} | {"points": []})
        s["points"].append({"year": r["year"], "value": float(r["value"])})
    async with ctx.db.system() as db:  # counts of public records only
        listed = await db.all("select category, count(*) as open from opportunities where country_code = %(c)s and status in ('verified_active','unverified_lead','upcoming') and coalesce(closes_at, 'infinity'::timestamptz) > now() group by category", c=c["code"])
    return {**c, "region": REGION_OF.get(c["code"]), "figures": list(series.values()), "open_opportunities": listed}


@router.get("/growth/compare")
async def compare(ctx: Public):
    """The latest year available for each country. Years can differ, so each figure carries its own."""
    return await ctx.db.all("select distinct on (i.code, i.country_code) i.country_code, c.name as country, i.code, i.name, i.unit, i.year, i.value::float8 as value, i.source, i.url from country_indicators i join country_config c on c.code = i.country_code order by i.code, i.country_code, i.year desc")


@router.get("/growth/sectors")
async def markets(ctx: Public, country: str | None = None):
    """What Afrivexis itself holds per sector: open listings and published companies."""
    return await keep(("markets", country), lambda: _markets(ctx, country))


async def _markets(ctx: Ctx, country: str | None) -> list[dict[str, Any]]:
    async with ctx.db.system() as db:
        return await db.all("""with top as (select id, coalesce(parent_id, id) as main from sectors),
          listed as (select t.main, count(distinct o.id) as n from opportunities o join opportunity_sectors x on x.opportunity_id = o.id join top t on t.id = x.sector_id
            where o.status in ('verified_active','unverified_lead','upcoming') and coalesce(o.closes_at, 'infinity'::timestamptz) > now() and (%(c)s::text is null or o.country_code = %(c)s) group by 1),
          firms as (select t.main, count(distinct p.id) as n from public_companies p join company_sectors k on k.organisation_id = p.id join top t on t.id = k.sector_id where %(c)s::text is null or p.country_code = %(c)s group by 1)
          select s.id, s.code, s.name, coalesce(l.n, 0) as open_opportunities, coalesce(f.n, 0) as companies from sectors s left join listed l on l.main = s.id left join firms f on f.main = s.id
          where s.parent_id is null and s.status = 'active' order by s.sort""", c=country)

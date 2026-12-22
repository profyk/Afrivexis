"""Country growth figures and market overviews."""
from typing import Any

from fastapi import APIRouter

from ..context import Public
from ..errors import not_found

router = APIRouter(tags=["growth"])


@router.get("/growth/countries/{code}")
async def country(code: str, ctx: Public):
    await ctx.feature("country_figures")
    c = await ctx.db.one("select code, name, currency, languages, authorities, status, coverage_note from country_config where code = %(c)s", c=code.upper())
    if not c:
        raise not_found("This country")
    rows = await ctx.db.all("select code, name, unit, year, value, source, url, retrieved_at from country_indicators where country_code = %(c)s order by code, year", c=c["code"])
    series: dict[str, dict[str, Any]] = {}
    for r in rows:
        s = series.setdefault(r["code"], {k: r[k] for k in ("code", "name", "unit", "source", "url", "retrieved_at")} | {"points": []})
        s["points"].append({"year": r["year"], "value": float(r["value"])})
    return {**c, "figures": list(series.values()),
            "open_opportunities": await ctx.db.all("select category, count(*) as open from opportunities where country_code = %(c)s and status in ('verified_active','unverified_lead','upcoming') and (closes_at is null or closes_at > now()) group by category", c=c["code"])}


@router.get("/growth/compare")
async def compare(ctx: Public):
    """The latest year available for each country. Years can differ, so each figure carries its own."""
    return await ctx.db.all("select distinct on (i.code, i.country_code) i.country_code, c.name as country, i.code, i.name, i.unit, i.year, i.value::float8 as value, i.source, i.url from country_indicators i join country_config c on c.code = i.country_code order by i.code, i.country_code, i.year desc")


@router.get("/growth/sectors")
async def markets(ctx: Public, country: str | None = None):
    """What Afrivexis itself holds per sector: open listings and published companies."""
    async with ctx.db.system() as db:
        return await db.all("""select s.id, s.code, s.name,
        (select count(distinct o.id) from opportunity_sectors x join sectors c on c.id = x.sector_id join opportunities o on o.id = x.opportunity_id where s.id in (c.id, c.parent_id) and o.status in ('verified_active','unverified_lead','upcoming') and (o.closes_at is null or o.closes_at > now()) and (%(c)s::text is null or o.country_code = %(c)s)) as open_opportunities,
        (select count(*) from public_companies p where exists (select 1 from company_sectors k join sectors c on c.id = k.sector_id where k.organisation_id = p.id and s.id in (c.id, c.parent_id)) and (%(c)s::text is null or p.country_code = %(c)s)) as companies
      from sectors s where s.parent_id is null and s.status = 'active' order by s.sort""", c=country)

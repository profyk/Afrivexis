"""Official country figures from the World Bank Indicators API (CC BY 4.0)."""
from __future__ import annotations

import httpx

from ..db import transaction
from .http import get

BASE = "https://api.worldbank.org/v2"
INDICATORS = {  # code -> (name, unit)
    "NY.GDP.MKTP.CD": ("Size of the economy (GDP)", "US$"),
    "NY.GDP.MKTP.KD.ZG": ("Economic growth", "% a year"),
    "BX.KLT.DINV.CD.WD": ("Foreign direct investment, net inflows", "US$"),
    "SP.POP.TOTL": ("Population", "people"),
    "SL.UEM.1524.ZS": ("Youth unemployment, ages 15 to 24 (modelled estimate)", "% of young people in the labour force"),
    "IT.NET.USER.ZS": ("People using the internet", "% of population"),
    "NV.AGR.TOTL.ZS": ("Agriculture, forestry and fishing", "% of GDP"),
    "NV.IND.TOTL.ZS": ("Industry, including construction", "% of GDP"),
    "NV.IND.MANF.ZS": ("Manufacturing", "% of GDP"),
    "NY.GDP.MINR.RT.ZS": ("Mineral rents", "% of GDP"),
    "NV.SRV.TOTL.ZS": ("Services", "% of GDP"),
    "NE.EXP.GNFS.ZS": ("Exports of goods and services", "% of GDP"),
    "FP.CPI.TOTL.ZG": ("Inflation, consumer prices", "% a year"),
}


def parse(payload: object) -> list[dict]:
    """The API answers [page details, rows]. Years without a figure are skipped, never filled in."""
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise ValueError("Unexpected answer from the World Bank")
    return [{"country": r["country"]["id"], "code": r["indicator"]["id"], "year": int(r["date"]), "value": r["value"]} for r in payload[1] if r.get("value") is not None]


async def update() -> int:
    async with transaction() as db:
        if not await db.val("select enabled from feature_flags where key = 'country_figures'"):
            return 0
        if await db.val("select max(retrieved_at) > now() - interval '7 days' from country_indicators"):
            return 0
        ours = {r["code"] for r in await db.all("select code from country_config where continent = 'Africa'")}
    n = 0
    async with httpx.AsyncClient(timeout=90) as client:
        for code, (name, unit) in INDICATORS.items():
            # We ask for every country and keep ours. A long list of codes is refused, and so is a list with a code the World Bank lacks (EH).
            r = await get(client, f"{BASE}/country/all/indicator/{code}", {"format": "json", "mrv": 10, "per_page": 5000})
            r.raise_for_status()
            async with transaction() as db:
                for x in (x for x in parse(r.json()) if x["country"] in ours):
                    await db.run("""insert into country_indicators (country_code, code, name, unit, year, value, source, url) values (%(country)s, %(code)s, %(n)s, %(un)s, %(year)s, %(value)s, 'World Bank, World Development Indicators (CC BY 4.0)', %(url)s)
                        on conflict (country_code, code, year) do update set value = excluded.value, name = excluded.name, unit = excluded.unit, retrieved_at = now()""",
                                 **x, n=name, un=unit, url=f"https://data.worldbank.org/indicator/{code}?locations={x['country']}")
                    n += 1
    return n

"""Explains how well an opportunity fits a company. A score is a fit, never a chance of winning."""
from __future__ import annotations

import re
from datetime import date
from typing import Any
from uuid import UUID

from .db import Db

WEIGHTS = {"sector": 40, "words": 25, "country": 20, "requirements": 15}
STOP = set("and the for with from supply provision services service appointment tender request quotation proposal period months years south africa african company business".split())
KINDS = {"tax": "tax_status", "b-bbee": "bbbee", "bbbee": "bbbee", "bee ": "bbbee", "csd": "csd", "central supplier": "csd", "cidb": "cidb", "coid": "coida", "compensation": "coida",
         "company registration": "company_registration", "cipc": "company_registration", "insurance": "insurance"}


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


async def company_facts(db: Db, org: UUID) -> dict[str, Any]:
    o = await db.one("select o.name, o.kind, o.country_code, o.registration_number, c.description, c.tagline, c.operating_countries, c.region_id from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s", o=org)
    assert o
    sectors = await db.all("select s.id, s.parent_id, s.name from company_sectors c join sectors s on s.id = c.sector_id where c.organisation_id = %(o)s", o=org)
    offers = await db.all("select name, coalesce(category, '') as category, coalesce(description, '') as description from company_offerings where organisation_id = %(o)s", o=org)
    certs = await db.all("select name, valid_until from company_certifications where organisation_id = %(o)s", o=org)
    papers = await db.all("select kind, name, valid_until from compliance_items where organisation_id = %(o)s", o=org)
    mine = words(" ".join(f"{x['name']} {x['category']} {x['description']}" for x in offers))
    # Words that mean the same, also in other languages, so a French notice for "engrais" reaches someone who sells fertiliser.
    same = {r["word"]: r["means"].replace("_", " ") for r in await db.all("select word, means from match_words where means in (select means from match_words where word = any(%(w)s) or means = any(%(w)s))", w=list(mine))}
    return {**o, "same": same, "sectors": sectors, "certs": certs, "papers": papers, "offer_words": mine, "profile_words": words(f"{o['tagline'] or ''} {o['description'] or ''}"), "offers": len(offers)}


def score(c: dict[str, Any], o: dict[str, Any], sectors: list[dict[str, Any]], reqs: list[dict[str, Any]], today: date) -> dict[str, Any]:
    matched: list[str] = []
    missing: list[str] = []
    unknown: list[str] = []
    points = 0.0
    mine = {s["id"] for s in c["sectors"]}
    broad = mine | {s["parent_id"] for s in c["sectors"] if s["parent_id"]}
    exact = [s["name"] for s in sectors if s["id"] in mine]
    near = [s["name"] for s in sectors if s["id"] in broad or s["parent_id"] in broad]
    if exact:
        points += WEIGHTS["sector"]
        matched.append("Sector: " + ", ".join(exact))
    elif near:
        points += WEIGHTS["sector"] * 0.6
        matched.append("Related sector: " + ", ".join(near))
    elif not sectors:
        unknown.append("The listing has no sector")
    text = words(f"{o['title']} {o['description']}")
    low_text = f"{o['title']} {o['description']}".lower()
    said = set(re.findall(r"[^\W\d_]+", low_text))
    other = {means for word, means in c.get("same", {}).items() if (word in low_text if " " in word else word in said)} - c["offer_words"]
    offered = (text & c["offer_words"]) | other
    hits = sorted(offered) or sorted(text & c["profile_words"])
    if hits:
        points += WEIGHTS["words"] * min(1, len(hits) / 3) * (1 if offered else 0.6)
        matched.append("Your products or description mention: " + ", ".join(hits[:5]))
    elif not c["offers"]:
        unknown.append("Add products or services to improve this match")
    if o["country_code"] in {c["country_code"], *(c["operating_countries"] or [])}:
        points += WEIGHTS["country"]
        matched.append("You work in this country")
    else:
        missing.append("You have not listed this country as one you work in")
    have = 0
    for r in reqs:
        d = r["description"]
        low = d.lower() + " "
        kind = next((v for k, v in KINDS.items() if k in low), None)
        found = [p for p in c["papers"] if kind and p["kind"] == kind] or [p for p in c["certs"] if words(p["name"]) and words(p["name"]) <= words(d)]
        live = [p for p in found if not p["valid_until"] or p["valid_until"] >= today]
        if live:
            have += 1
            matched.append(f"You have: {live[0]['name']}")
        elif found:
            missing.append(f"Expired: {found[0]['name']} (needed: {d})")
        elif r["kind"] == "registration" and c["kind"] in ("individual", "informal"):
            missing.append(f"Needs formal registration: {d}")
        else:
            unknown.append(d)
    if reqs:
        points += WEIGHTS["requirements"] * have / len(reqs)
    else:
        unknown.append("The listing does not state its requirements. Check the original notice")
    return {"score": round(points), "matched": matched, "missing": missing, "unknown": unknown,
            "note": "This shows how closely the listing fits your profile. It is not a chance of winning and does not confirm that you qualify."}


async def details(db: Db, ids: list[UUID]) -> tuple[dict[UUID, list], dict[UUID, list]]:
    s: dict[UUID, list] = {i: [] for i in ids}
    r: dict[UUID, list] = {i: [] for i in ids}
    for x in await db.all("select os.opportunity_id, s.id, s.parent_id, s.name from opportunity_sectors os join sectors s on s.id = os.sector_id where os.opportunity_id = any(%(i)s)", i=ids):
        s[x["opportunity_id"]].append(x)
    for x in await db.all("select opportunity_id, kind, description, mandatory from opportunity_requirements where opportunity_id = any(%(i)s) order by sort", i=ids):
        r[x["opportunity_id"]].append(x)
    return s, r


async def matches(db: Db, org: UUID, limit: int = 20) -> list[dict[str, Any]]:
    from .search import CARD
    c = await company_facts(db, org)
    ids = list({s["id"] for s in c["sectors"]} | {s["parent_id"] for s in c["sectors"] if s["parent_id"]})
    query = " or ".join([*sorted(c["offer_words"])[:40], *(f'"{w}"' for w in sorted(c["same"])[:60] if '"' not in w)])
    rows = await db.all(
        f"""select {CARD}, o.description from app.opportunities o join app.data_sources s on s.id = o.source_id
            where o.status in ('verified_active','unverified_lead','upcoming') and coalesce(o.closes_at, 'infinity'::timestamptz) > now() and o.category <> 'work'
              and not exists (select 1 from app.saved_opportunities d where d.opportunity_id = o.id and d.stage = 'dismissed' and (d.organisation_id = %(o)s))
              and (exists (select 1 from app.opportunity_sectors os join app.sectors x on x.id = os.sector_id where os.opportunity_id = o.id and (x.id = any(%(ids)s) or x.parent_id = any(%(ids)s)))
                or (%(q)s <> '' and o.search @@ websearch_to_tsquery('english', %(q)s)))
            order by (o.country_code = any(%(cc)s)) desc, coalesce(o.closes_at, 'infinity'::timestamptz) limit 300""",  # noqa: S608
        o=org, ids=ids, q=query, cc=[c["country_code"], *(c["operating_countries"] or [])])
    sectors, reqs = await details(db, [r["id"] for r in rows])
    today = date.today()
    for r in rows:
        r["match"] = score(c, r, sectors[r["id"]], reqs[r["id"]], today)
        r.pop("description")
    return sorted((r for r in rows if r["match"]["score"] >= 30), key=lambda r: -r["match"]["score"])[:limit]

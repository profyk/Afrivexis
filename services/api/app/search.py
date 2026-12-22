"""Opportunity search, shared by the website, alerts, calendar, partner API and assistant."""
from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

CATEGORY = Literal["procurement", "funding", "support_programme", "trade", "work", "community_project"]
LIVE = ("verified_active", "unverified_lead", "upcoming")


class OppFilters(BaseModel):
    model_config = ConfigDict(extra="ignore")
    q: str | None = None
    category: CATEGORY | None = None
    type: str | None = None
    country: str | None = None
    region_id: UUID | None = None
    sector_id: UUID | None = None
    procurement_class: Literal["goods", "works", "services"] | None = None
    buyer: str | None = None
    status: Literal["open", "verified", "closed", "all"] = "open"
    closing_within: int | None = None
    group: Literal["youth", "women", "first_business", "township_rural", "disabled_people"] | None = None
    pay: Literal["paid", "unpaid", "training", "volunteer"] | None = None
    sort: Literal["closing", "newest", "relevance"] = "closing"


CARD = """o.id, o.ref, o.category, o.type, o.title, o.buyer_name, o.country_code, o.region_id, o.location, o.procurement_class, o.published_on, o.closes_at, o.timezone,
  app.effective_status(o.status, o.closes_at) as status, o.value_min, o.value_max, o.currency, o.details, o.for_groups, o.last_checked_at, o.verified_at, o.first_published_at,
  o.official, left(o.description, 280) as excerpt, s.name as source_name, o.source_url,
  (select coalesce(array_agg(x.name order by x.name), '{}') from app.opportunity_sectors os join app.sectors x on x.id = os.sector_id where os.opportunity_id = o.id) as sectors"""


def where(f: OppFilters) -> tuple[str, dict[str, Any]]:
    c, p = ["app.opp_public(o.status)"], {}
    if f.q and f.q.strip():
        c.append("(o.search @@ websearch_to_tsquery('english', %(q)s) or o.ref = upper(%(q)s) or o.source_reference = %(q)s)")
        p["q"] = f.q.strip()[:200]
    for field, col in [("category", "o.category"), ("type", "o.type"), ("country", "o.country_code"), ("region_id", "o.region_id"), ("procurement_class", "o.procurement_class")]:
        if (v := getattr(f, field)) is not None:
            c.append(f"{col} = %({field})s")
            p[field] = v
    if f.sector_id:
        c.append("exists (select 1 from app.opportunity_sectors os join app.sectors x on x.id = os.sector_id where os.opportunity_id = o.id and %(sector)s in (x.id, x.parent_id))")
        p["sector"] = f.sector_id
    if f.buyer:
        c.append("o.buyer_name ilike %(buyer)s")
        p["buyer"] = "%" + f.buyer.replace("%", "").replace("_", r"\_") + "%"
    if f.group:
        c.append("o.for_groups @> array[%(grp)s]")
        p["grp"] = f.group
    if f.pay:
        c.append("o.details->>'pay' = %(pay)s")
        p["pay"] = f.pay
    # Expired records never count as open, whatever their stored status says.
    if f.status == "open":
        c.append("o.status in ('verified_active','unverified_lead','upcoming') and (o.closes_at is null or o.closes_at > now())")
    elif f.status == "verified":
        c.append("o.status = 'verified_active' and (o.closes_at is null or o.closes_at > now())")
    elif f.status == "closed":
        c.append("(o.status in ('closed','cancelled') or o.closes_at <= now())")
    if f.closing_within:
        c.append("o.closes_at between now() and now() + make_interval(days => %(days)s)")
        p["days"] = min(f.closing_within, 365)
    return " and ".join(c), p


def order(f: OppFilters) -> str:
    if f.sort == "relevance" and f.q:
        return "ts_rank(o.search, websearch_to_tsquery('english', %(q)s)) desc, o.closes_at nulls last, o.id"
    if f.sort == "newest" or f.status == "closed":
        return "o.first_published_at desc nulls last, o.id"
    return "o.closes_at nulls last, o.id"


def listing(f: OppFilters) -> tuple[str, dict[str, Any]]:
    cond, params = where(f)
    return f"select {CARD}, count(*) over() as total_ from app.opportunities o join app.data_sources s on s.id = o.source_id where {cond} order by {order(f)}", params  # noqa: S608

"""Products from every seller. African suppliers always come first. Sellers from other continents follow, with a label, once a person has checked the company and the product."""
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter

from ..context import Ctx, Public, User
from ..errors import conflict, invalid, not_found
from ..forbidden import ELSEWHERE, needs_licence, refuse
from ..notify import notify_org
from ..scam import caution, warnings
from ..search import COUNTED
from .common import AFRICA, In, Page, Reason, Size, entitlement
from .media import public_picture, shown
from .stories import _outsider
from .trade import check_proof, for_product

router = APIRouter(tags=["products"])
CARD = """p.id, p.name, p.category, left(p.description, 240) as excerpt, p.condition, p.made_in, p.price_from::float8 as price_from, p.currency, p.price_unit, p.minimum_order, p.delivers_to, p.company, p.slug, p.country_code, p.city, p.verification_level, p.international"""


# ---------- What the public sees ----------
async def pictures(ctx: Ctx, items: list[dict[str, Any]]) -> None:
    """The first approved picture of each product."""
    found: dict[UUID, dict[str, Any]] = {}
    if items and await ctx.on("media"):
        async with ctx.db.system() as db:
            found = {r["offering_id"]: r for r in await db.all("select distinct on (offering_id) offering_id, about, path from media where offering_id = any(%(i)s) and kind = 'picture' and status = 'shown' order by offering_id, sort, created_at", i=[x["id"] for x in items])}
    for x in items:
        x["picture"] = public_picture(found[x["id"]]) if x["id"] in found else None


@router.get("/products")
async def search(ctx: Public, q: str | None = None, sector_id: UUID | None = None, delivers_to: str | None = None, condition: Literal["new", "refurbished", "used"] | None = None, origin: Literal["africa", "international"] | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("companies")
    # An African supplier who named no delivery countries is still found in the countries it works in or exports to.
    cond = """(%(q)s::text is null or p.search @@ websearch_to_tsquery('english', %(q)s)) and (%(c)s::text is null or p.condition = %(c)s)
          and (%(s)s::uuid is null or p.sector_id in (select id from sectors where %(s)s in (id, parent_id)) or (p.sector_id is null and exists (select 1 from company_sectors x join sectors s on s.id = x.sector_id where x.organisation_id = p.organisation_id and %(s)s in (s.id, s.parent_id))))
          and (%(d)s::text is null or %(d)s = any(p.delivers_to) or (not p.international and cardinality(p.delivers_to) = 0 and (p.country_code = %(d)s or %(d)s = any(p.operating_countries) or %(d)s = any(p.export_markets))))"""
    args = {"q": q.strip()[:200] if q and q.strip() else None, "s": sector_id, "c": condition, "d": delivers_to}
    async with ctx.db.system() as db:  # reads only the public view
        n = await db.one(f"select count(*) filter (where not international) as africa, count(*) filter (where international) as international from (select p.international from public_products p where {cond} limit {COUNTED + 1}) x", **args)  # noqa: S608
        assert n
        total = min(n[origin] if origin else n["africa"] + n["international"], COUNTED)
        items = await db.all(f"select {CARD} from public_products p where {cond} and (%(o)s::text is null or p.international = (%(o)s = 'international')) order by p.international, p.verification_level desc, p.name, p.id limit %(limit_)s offset %(offset_)s",  # noqa: S608
                             **args, o=origin, limit_=size, offset_=(page - 1) * size)
    await pictures(ctx, items)
    return {"items": items, "total": total, "more": n["africa"] + n["international"] > COUNTED, "africa": n["africa"], "international": n["international"], "page": page, "size": size}


@router.get("/products/{pid}")
async def product(pid: UUID, ctx: Public):
    await ctx.feature("companies")
    async with ctx.db.system() as db:
        p = await db.one("select p.*, p.price_from::float8 as price_from, s.name as sector, s.code as sector_code, coalesce(s.caution, t.caution) as sector_caution, app.looked_at_first(p.organisation_id, p.sector_id) as looked_at from public_products p left join sectors s on s.id = p.sector_id left join sectors t on t.id = s.parent_id where p.id = %(p)s", p=pid)
        if not p:
            raise not_found("This product")
        p.pop("search")
        p["trade"] = await for_product(ctx, db, p)
        p["caution"] = await caution(db, p["organisation_id"])
        p["warnings"] = await warnings(db, p["name"], p["description"])
        # Before someone buys abroad, show who sells the same kind of thing in Africa. The kind of product says it best, and any word of it may match.
        p["african"] = [] if not p["international"] else await db.all(f"""select {CARD} from public_products p, (select nullif(replace(plainto_tsquery('english', %(n)s)::text, '&', '|'), '')::tsquery as words) w
            where not p.international and p.search @@ w.words order by ts_rank(p.search, w.words) desc, p.verification_level desc, p.name limit 4""", n=p["category"] or p["name"])  # noqa: S608
    await pictures(ctx, p["african"])
    p["media"] = await shown(ctx, "product", pid)
    return p


# ---------- Seller from abroad ----------
async def check_product(ctx: Ctx, org: UUID, body: Any, iid: UUID | None = None) -> None:
    """What every product must say. Sellers from other continents answer more, because their buyers cannot visit them."""
    if any(c not in AFRICA for c in body.delivers_to):
        raise invalid("delivers_to", "Choose countries in Africa.")
    if body.price_from is not None and not body.currency:
        raise invalid("currency", "Choose the currency of the price.")
    refuse("name", body.name)
    refuse("description", body.category, body.description)
    if body.kind != "capability" and needs_licence(body.name):
        raise invalid("name", ELSEWHERE)
    await check_proof(ctx.db, body.made_in, body.origin_proof)
    if not await ctx.db.val("select international from organisations where id = %(o)s", o=org):
        return
    await ctx.feature("international_sellers")
    if body.kind != "product":
        raise invalid("kind", "Sellers outside Africa show products and machinery only.")
    for field, text in (("description", "Describe the product."), ("sector_id", "Choose the sector it belongs to."), ("condition", "Say whether it is new, refurbished or used."), ("made_in", "Say where it is made."), ("delivers_to", "Choose at least one African country you deliver to."), ("delivery_terms", "Choose the delivery terms, so buyers know what the price covers.")):
        if not getattr(body, field):
            raise invalid(field, text)
    if not body.lawful:
        raise invalid("lawful", "Confirm that the product is real, legal to export and not on the list of things nobody may sell here.")
    most = await entitlement(ctx.db, "international_products", org=org)
    if iid is None and await ctx.db.val("select count(*) from company_offerings where organisation_id = %(o)s", o=org) >= (most or 10):  # a few can be prepared before there is a plan
        raise conflict("full", f"You can add {most} products on your plan." if most else "You can prepare 10 products before you have a plan.")


@router.get("/organisations/{org}/selling")
async def selling(org: UUID, ctx: User):
    """The steps a seller from abroad takes before African buyers see anything."""
    await ctx.require(org, "org.read")
    async with ctx.db.system() as db:
        o = await db.one("""select o.international, o.country_code, app.may_sell_here(o.id) as open, c.published, (select may_sell from country_config where code = o.country_code) as country_open,
              (select status from verification_cases v where v.organisation_id = o.id and v.level = 2 order by v.created_at desc limit 1) as check_status,
              (select max(expires_on) from verification_cases v where v.organisation_id = o.id and v.level = 2 and v.status = 'approved' and v.expires_on >= current_date) as checked_until
            from organisations o join company_profiles c on c.organisation_id = o.id where o.id = %(o)s""", o=org)
        if not o or not o["international"]:
            raise not_found("This page")
        o["products"] = await db.all("select id, name, is_public, review_status, review_note from company_offerings where organisation_id = %(o)s order by created_at", o=org)
    o["products_allowed"] = await entitlement(ctx.db, "international_products", org=org)
    return o


# ---------- Staff review ----------
# Two kinds of offer wait for a person: everything from a seller abroad, and everything in an industry where a wrong product can hurt people, such as health.
desk = APIRouter(prefix="/desk/products", tags=["products"])


@desk.get("")
async def queue(ctx: User, status: Literal["waiting", "approved", "refused"] = "waiting", origin: Literal["africa", "international"] | None = None):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        rows = await db.all("""select f.id, f.kind, f.name, f.category, f.description, f.condition, f.made_in, f.price_from::float8 as price_from, f.currency, f.price_unit, f.minimum_order, f.lead_time_days, f.delivers_to, f.delivery_terms, f.hs_code, f.warranty, f.after_sales,
              f.review_note, f.updated_at, s.name as sector, o.id as organisation_id, o.name as company, o.country_code, o.official_url, o.verification_level, o.international, c.sector_details, case when o.international then app.may_sell_here(o.id) else c.published end as open,
              (select array_agg(distinct coalesce(x.check_guide, y.check_guide)) from sectors x left join sectors y on y.id = x.parent_id where (x.check_first or y.check_first) and (x.id = f.sector_id or x.id in (select sector_id from company_sectors where organisation_id = o.id))) as look_for
            from company_offerings f join organisations o on o.id = f.organisation_id join company_profiles c on c.organisation_id = o.id left join sectors s on s.id = f.sector_id
            where f.review_status = %(s)s and f.is_public and o.status = 'active' and (%(o)s::text is null or o.international = (%(o)s = 'international')) order by f.updated_at limit 100""", s=status, o=origin)
        numbers = await db.all("select key, label, register_name, register_url from sector_fields where active and register_url is not null order by sort")
        media = await db.all("select id, offering_id, kind, about, path, width, height, size_bytes, small_bytes, provider, video_id, seconds, status from media where offering_id = any(%(i)s) and status in ('waiting','shown') order by sort, created_at", i=[r["id"] for r in rows])
        for r in rows:
            given = r.pop("sector_details")
            r["numbers"] = [{**{k: n[k] for k in ("label", "register_name", "register_url")}, "value": given[n["key"]]} for n in numbers if given.get(n["key"])]
            r["warnings"] = await warnings(db, r["name"], r["description"])
            r["media"] = [public_picture(m) for m in media if m["offering_id"] == r["id"]]
    return rows


class ProductReview(In):
    approve: bool
    note: Reason
    version: datetime         # the last change the reviewer saw
    looked: bool = False      # read everything and looked at every picture
    allowed: bool = False     # legal to sell and import, and not a copy of somebody else's brand


@desk.post("/{pid}")
async def review(pid: UUID, body: ProductReview, ctx: User):
    await ctx.require_staff("content.publish")
    if body.approve and not (body.looked and body.allowed):
        raise conflict("checks_missing", "Confirm that you looked at everything, and that this may be sold.")
    async with ctx.db.system() as db:
        f = await db.one("select f.id, f.name, f.organisation_id, f.updated_at, o.international, c.published from company_offerings f join organisations o on o.id = f.organisation_id join company_profiles c on c.organisation_id = o.id where f.id = %(p)s and f.review_status in ('waiting','approved') for update of f", p=pid)
        if not f:
            raise not_found("This product")
        await _outsider(ctx, db, f["organisation_id"])
        if body.approve and f["updated_at"] != body.version:
            raise conflict("changed", "The seller changed this after you opened it. Load it again.")
        await db.run("update company_offerings set review_status = %(s)s, review_note = %(n)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(p)s", s="approved" if body.approve else "refused", n=body.note, u=ctx.uid, p=pid)
        if body.approve:
            await db.run("update media set status = 'shown', reviewed_by = %(u)s, reviewed_at = now() where offering_id = %(p)s and status = 'waiting'", u=ctx.uid, p=pid)
        live = await db.val("select app.may_sell_here(%(o)s)", o=f["organisation_id"]) and f["published"] if f["international"] else f["published"]
    await ctx.audit("product.approved" if body.approve else "product.refused", org=f["organisation_id"], target=("product", pid), reason=body.note)
    text = body.note if not body.approve else "Buyers can see it now." if live else "Buyers see it once your company check, your plan and your public page are in place." if f["international"] else "Buyers see it once your company page is public."
    await notify_org(ctx.db, f["organisation_id"], "company.edit", "work", f"{'Your offer is approved' if body.approve else 'About your offer'}: {f['name']}", text, f"/orgs/{f['organisation_id']}/{'selling' if f['international'] else 'company'}")
    return {"ok": True}

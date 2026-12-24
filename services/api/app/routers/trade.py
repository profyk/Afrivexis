"""African trade rules as a reference. Says which agreement may lower customs duty between two countries, which proof it needs and where that is written. Never a rate, a promise or advice."""
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, Public, User
from ..db import Db
from ..errors import conflict, invalid, not_found
from .common import AFRICA, In, Reason, Short

router = APIRouter(prefix="/trade", tags=["trade"])
desk = APIRouter(prefix="/desk/trade", tags=["trade"])
Code = Annotated[str, Field(pattern="^[A-Z]{2}$")]
Link = Annotated[str, Field(pattern="^https://", max_length=500)]
Topic = Literal["trade", "transport", "farming", "farm_help", "extractives", "extractives_help", "extractives_fraud", "minerals_find", "minerals_start", "invention"]
CURRENT = "active and check_again_on >= current_date"


async def route(db: Db, made_in: str | None, to: Iterable[str]) -> dict[str, Any]:
    """Groups the countries goods go to by the agreement that may help there. A country without one is named, so nobody has to guess."""
    to = sorted({c for c in to if c in AFRICA and c != made_in})
    out: dict[str, Any] = {"made_in": made_in, "african": made_in in AFRICA if made_in else None, "areas": [], "none": [], "rules": []}
    if not out["african"] or not to:
        return out
    # Both countries must already trade under the agreement, and both facts must still be current.
    best = await db.all(f"""select distinct on (b.country_code) b.country_code as country, a.code, a.name, a.kind, a.rank, a.lowers, a.needs, a.proof, a.source_url, least(a.checked_on, m.checked_on, b.checked_on) as checked_on
        from (select * from trade_areas where {CURRENT}) a join trade_area_members m on m.area_code = a.code and m.country_code = %(f)s and m.status = 'trading' and m.check_again_on >= current_date
        join trade_area_members b on b.area_code = a.code and b.country_code = any(%(t)s) and b.status = 'trading' and b.check_again_on >= current_date order by b.country_code, a.rank""", f=made_in, t=to)  # noqa: S608
    areas: dict[str, dict[str, Any]] = {}
    for r in sorted(best, key=lambda r: (r["rank"], r["country"])):
        country, checked = r.pop("country"), r.pop("checked_on")
        area = areas.setdefault(r["code"], {**r, "countries": [], "checked_on": checked})
        area["countries"].append(country)
        area["checked_on"] = min(area["checked_on"], checked)
    out["areas"] = list(areas.values())
    out["none"] = [c for c in to if not any(c in a["countries"] for a in areas.values())]
    if areas:
        out["rules"] = await db.all(f"select area_code, country_code, audience, title, body, source_url, checked_on from trade_rules where {CURRENT} and topic = 'trade' and (area_code is null or area_code = any(%(a)s)) and (country_code is null or (audience <> 'buyer' and country_code = %(f)s) or (audience <> 'seller' and country_code = any(%(t)s))) order by sort, title",  # noqa: S608
                                    a=list(areas), f=made_in, t=to)
    return out


async def for_product(ctx: Ctx, db: Db, p: dict[str, Any]) -> dict[str, Any] | None:
    """What the product page shows. A supplier who named no delivery countries is read as delivering where it works and exports."""
    if not await ctx.on("trade_rules"):
        return None
    return await route(db, p["made_in"], p["delivers_to"] or ([] if p["international"] else [p["country_code"], *p["operating_countries"], *p["export_markets"]]))


async def check_proof(db: Db, made_in: str | None, proof: list[str]) -> None:
    """A supplier can only offer the proof of an agreement that covers the country the product is made in."""
    if not proof:
        return
    if not made_in:
        raise invalid("made_in", "Say where the product is made before you offer proof of origin.")
    good = await db.val("select count(*) from trade_area_members m join trade_areas a on a.code = m.area_code and a.active and a.proof is not null where m.area_code = any(%(p)s) and m.country_code = %(c)s and m.status = 'trading'", p=list(set(proof)), c=made_in)
    if good != len(set(proof)):
        raise invalid("origin_proof", "Choose only agreements that cover the country where the product is made.")


# ---------- What everyone sees ----------
@router.get("")
async def overview(ctx: Public):
    await ctx.feature("trade_rules")
    async with ctx.db.system() as db:
        areas = await db.all(f"select code, name, kind, lowers, needs, proof, source_url, checked_on from trade_areas where {CURRENT} order by rank")  # noqa: S608
        members = await db.all("select area_code, country_code, status, note, source_url from trade_area_members where check_again_on >= current_date order by country_code")
        rules = await db.all(f"select area_code, country_code, audience, title, body, source_url, checked_on from trade_rules where {CURRENT} and topic = 'trade' order by sort, title")  # noqa: S608
    for a in areas:
        a["members"] = [{k: v for k, v in m.items() if k != "area_code"} for m in members if m["area_code"] == a["code"]]
    shown = {a["code"] for a in areas}
    return {"areas": areas, "rules": [r for r in rules if r["area_code"] is None or r["area_code"] in shown]}


@router.get("/rules")
async def rules(ctx: Public, topic: Topic = "trade", country_code: Code | None = None):
    """The current rules on one topic. A country also gets the rules that hold everywhere."""
    await ctx.feature("trade_rules")
    async with ctx.db.system() as db:
        return await db.all(f"select code, area_code, country_code, audience, title, body, source_url, checked_on from trade_rules where {CURRENT} and topic = %(t)s and (%(c)s::text is null or country_code is null or country_code = %(c)s) order by sort, title", t=topic, c=country_code)  # noqa: S608


@router.get("/route")
async def between(made_in: Code, to: Code, ctx: Public):
    await ctx.feature("trade_rules")
    if to not in AFRICA:
        raise invalid("to", "Choose a country in Africa.")
    async with ctx.db.system() as db:
        return await route(db, made_in, [to])


# ---------- Staff keep it current ----------
class Checked(In):
    """The person opened the official page and compared it."""
    source_url: Link
    check_again_on: date
    note: Reason

    def dates(self) -> dict[str, Any]:
        today = date.today()
        if not today < self.check_again_on <= today + timedelta(days=366):
            raise invalid("check_again_on", "Choose a day within the next year.")
        return {"source_url": self.source_url, "checked_on": today, "check_again_on": self.check_again_on}


class AreaIn(Checked):
    lowers: Annotated[str, Field(min_length=10, max_length=600)]
    needs: Annotated[str, Field(min_length=10, max_length=600)]
    active: bool = True
    members_too: bool = False   # the whole list of countries was compared as well


class MemberIn(Checked):
    status: Literal["trading", "waiting"]
    member_note: Annotated[str, Field(max_length=300)] | None = None


class RuleIn(Checked):
    topic: Topic = "trade"
    area_code: str | None = None
    country_code: Code | None = None
    audience: Literal["both", "buyer", "seller"]
    title: Short
    body: Annotated[str, Field(min_length=10, max_length=1500)]
    active: bool = True


@desk.get("")
async def everything(ctx: User):
    await ctx.require_staff("rules.manage")
    async with ctx.db.system() as db:
        areas = await db.all("select *, check_again_on < current_date as late, check_again_on <= current_date + 14 as due from trade_areas order by rank")
        members = await db.all("select *, check_again_on < current_date as late, check_again_on <= current_date + 14 as due from trade_area_members order by status, country_code")
        rules = await db.all("select *, check_again_on < current_date as late, check_again_on <= current_date + 14 as due from trade_rules order by sort, title")
    return {"areas": [{**a, "members": [m for m in members if m["area_code"] == a["code"]]} for a in areas], "rules": rules}


@desk.put("/areas/{code}")
async def change_area(code: str, body: AreaIn, ctx: User):
    await ctx.require_staff("rules.manage")
    dates = body.dates()
    async with ctx.db.system() as db:
        if not await db.run("update trade_areas set lowers = %(l)s, needs = %(n)s, active = %(a)s, source_url = %(source_url)s, checked_on = %(checked_on)s, check_again_on = %(check_again_on)s, updated_by = %(u)s, updated_at = now() where code = %(c)s", l=body.lowers, n=body.needs, a=body.active, u=ctx.uid, c=code, **dates):
            raise not_found("This agreement")
        if body.members_too:
            await db.run("update trade_area_members set checked_on = %(c)s, check_again_on = %(d)s where area_code = %(a)s", c=dates["checked_on"], d=dates["check_again_on"], a=code)
    await ctx.audit("trade.area", target=("trade_area", code), changes={"active": body.active, "members_checked": body.members_too, "check_again_on": str(body.check_again_on)}, reason=body.note)
    return {"ok": True}


@desk.put("/areas/{code}/countries/{country}")
async def change_member(code: str, country: Code, body: MemberIn, ctx: User):
    await ctx.require_staff("rules.manage")
    if country not in AFRICA:
        raise invalid("country", "Choose a country in Africa.")
    dates = body.dates()
    async with ctx.db.system() as db:
        if not await db.val("select 1 from trade_areas where code = %(c)s", c=code):
            raise not_found("This agreement")
        await db.run("""insert into trade_area_members (area_code, country_code, status, note, source_url, checked_on, check_again_on) values (%(a)s, %(c)s, %(s)s, %(n)s, %(source_url)s, %(checked_on)s, %(check_again_on)s)
            on conflict (area_code, country_code) do update set status = excluded.status, note = excluded.note, source_url = excluded.source_url, checked_on = excluded.checked_on, check_again_on = excluded.check_again_on""", a=code, c=country, s=body.status, n=body.member_note, **dates)
    await ctx.audit("trade.country", target=("trade_area", f"{code}:{country}"), changes={"status": body.status}, reason=body.note)
    return {"ok": True}


@desk.delete("/areas/{code}/countries/{country}")
async def drop_member(code: str, country: Code, note: Reason, ctx: User):
    await ctx.require_staff("rules.manage")
    async with ctx.db.system() as db:
        if not await db.run("delete from trade_area_members where area_code = %(a)s and country_code = %(c)s", a=code, c=country):
            raise not_found("This country")
    await ctx.audit("trade.country_removed", target=("trade_area", f"{code}:{country}"), reason=note)
    return {"ok": True}


async def _save_rule(ctx: Ctx, body: RuleIn, rid: UUID | None) -> dict[str, Any]:
    await ctx.require_staff("rules.manage")
    if body.country_code and body.country_code not in AFRICA:
        raise invalid("country_code", "Choose a country in Africa.")
    row = {**body.model_dump(include={"topic", "area_code", "country_code", "audience", "title", "body", "active"}), **body.dates(), "updated_by": ctx.uid}
    async with ctx.db.system() as db:
        if body.area_code and not await db.val("select 1 from trade_areas where code = %(c)s", c=body.area_code):
            raise invalid("area_code", "Choose one of the agreements.")
        if rid is None:
            if await db.val("select count(*) from trade_rules") >= 500:
                raise conflict("too_many", "Remove a rule before you add another.")
            rid = (await db.insert("trade_rules", code=f"added_{uuid4().hex[:12]}", **row))["id"]
        elif not await db.run(f"update trade_rules set {', '.join(f'{k} = %({k})s' for k in row)}, updated_at = now() where id = %(rid)s", rid=rid, **row):  # noqa: S608
            raise not_found("This rule")
    await ctx.audit("trade.rule", target=("trade_rule", rid), changes={"title": body.title, "active": body.active}, reason=body.note)
    return {"id": rid}


@desk.post("/rules", status_code=201)
async def add_rule(body: RuleIn, ctx: User):
    return await _save_rule(ctx, body, None)


@desk.put("/rules/{rid}")
async def change_rule(rid: UUID, body: RuleIn, ctx: User):
    return await _save_rule(ctx, body, rid)

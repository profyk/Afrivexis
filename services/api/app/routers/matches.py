"""Businesses that fit each other, and the way from a match to a deal. The match worker in services/match writes the matches; here people read them and decide."""
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..context import Ctx, User
from ..db import Db
from ..errors import conflict, not_found
from ..match_notices import NOT_YET
from .common import In, Page, Size, Text
from .needs import SHOWN
from .network import ConnectIn, ask

router = APIRouter(tags=["business matching"])
# A page is read with one question to the database. The offer and the need are looked up again each time, so nobody sees one that is no longer public.
# Africa first, then what fits well, then the nearest. The town only counts when both sides wrote it.
TOWN = "(m.near = 'country' and length(sc.city) > 2 and strpos(lower(coalesce(n.place, '')), lower(sc.city)) > 0)"
ORDER = f"""m.near = 'abroad' and %(side)s = 'buyer', m.closeness = 'close' desc, case when %(side)s = 'buyer' then array_position(array['country','africa','abroad'], m.near) end, coalesce({TOWN}, false) and %(side)s = 'buyer' desc, m.points desc, m.id"""
LIST = f"""select m.id, m.near, coalesce({TOWN}, false) as same_town, row_number() over (partition by m.need_id order by {ORDER}) as place_, m.need_id, m.buyer_org, m.seller_org, m.offer_kind, m.offer_id, m.points, m.closeness, m.reasons, m.buyer_state, m.seller_state, m.created_at, count(*) over() as total_
    from business_matches m join business_needs n on n.id = m.need_id and n.state = 'open' and n.visibility <> 'private' and n.expires_on >= current_date
    join organisations b on b.id = m.buyer_org and b.status = 'active' join organisations s on s.id = m.seller_org and s.status = 'active'
    left join company_profiles sc on sc.organisation_id = m.seller_org and sc.published
    where m.state = 'open' and ((%(side)s = 'buyer' and m.buyer_org = %(o)s and m.buyer_state = any(%(states)s)) or (%(side)s = 'seller' and m.seller_org = %(o)s and m.seller_state = any(%(states)s) and not s.international))
      and (%(need)s::uuid is null or m.need_id = %(need)s) and (%(needs)s::uuid[] is null or m.need_id = any(%(needs)s)) and not exists (select 1 from organisation_blocks x where (x.organisation_id, x.blocked_org) in ((m.buyer_org, m.seller_org), (m.seller_org, m.buyer_org)))
      and (%(abroad)s or %(side)s = 'seller' or not {NOT_YET})
    order by {ORDER}"""  # noqa: S608 - only words from our own files
# How many sellers from abroad wait behind a good match in Africa.
BEHIND = f"""select count(*) from business_matches m join business_needs n on n.id = m.need_id and n.state = 'open' and n.visibility <> 'private' and n.expires_on >= current_date join organisations s on s.id = m.seller_org and s.status = 'active'
    where m.state = 'open' and m.buyer_org = %(o)s and m.buyer_state = any(%(states)s) and (%(need)s::uuid is null or m.need_id = %(need)s) and {NOT_YET}
      and not exists (select 1 from organisation_blocks x where (x.organisation_id, x.blocked_org) in ((m.buyer_org, m.seller_org), (m.seller_org, m.buyer_org)))"""  # noqa: S608
Side = Literal["buyer", "seller"]
VIEWS = {"open": ["new", "seen", "saved"], "new": ["new"], "saved": ["saved"], "dismissed": ["dismissed"]}


class AnswerIn(In):
    organisation_id: UUID
    state: Literal["seen", "saved", "dismissed"]


class FeedbackIn(In):
    organisation_id: UUID
    helpful: bool
    reason: Literal["wrong_product", "wrong_country", "wrong_amount", "too_expensive", "not_trusted", "other"] | None = None
    note: Annotated[str, Field(max_length=1000)] | None = None


class WriteIn(In):
    organisation_id: UUID
    message: Text


class StageIn(In):
    stage: Literal["contacted", "in_discussion", "negotiating", "won", "lost", "paused", "closed"]
    note: Annotated[str, Field(max_length=2000)] = ""
    next_step_on: date | None = None


async def _match(db: Db, ctx: Ctx, mid: UUID, org: UUID) -> tuple[dict[str, Any], Side]:
    """A stranger gets the same answer as for a match that does not exist."""
    m = await db.one("select m.*, s.international from business_matches m join organisations s on s.id = m.seller_org where m.id = %(m)s and %(o)s in (m.buyer_org, m.seller_org)", m=mid, o=org)
    if not m or not await ctx.can(org, "network.request"):
        raise not_found("This match")
    side: Side = "buyer" if m["buyer_org"] == org else "seller"
    if side == "seller" and m["international"]:  # buyers write first to sellers from outside Africa
        raise not_found("This match")
    return m, side


@router.get("/organisations/{org}/matches")
async def matches(org: UUID, ctx: User, side: Literal["buyer", "seller", "auto"] = "buyer", view: Literal["open", "new", "saved", "dismissed"] = "open", need: UUID | None = None, abroad: bool = False, page: Page = 1, size: Size = 20):
    await ctx.feature("business_matching")
    await ctx.require(org, "network.request")
    async with ctx.db.system() as db:
        if side == "auto":  # a farm sells maize and needs fertiliser: open the side where something waits, not the one its kind suggests
            both = {s: await db.page(LIST, page, size, o=org, side=s, states=VIEWS[view], need=need, needs=None, abroad=abroad) for s in ("buyer", "seller")}
            sells = await db.val("select supplies and not buys from organisations where id = %(o)s", o=org)
            order = ("seller", "buyer") if sells else ("buyer", "seller")
            side = next((s for s in order if any(r[f"{s}_state"] == "new" for r in both[s]["items"])), None) or next((s for s in order if both[s]["items"]), order[0])
            found = both[side]
        else:
            found = await db.page(LIST, page, size, o=org, side=side, states=VIEWS[view], need=need, needs=None, abroad=abroad)
        found |= {"side": side, "more_abroad": await db.val(BEHIND, o=org, states=VIEWS[view], need=need) if side == "buyer" and not abroad else 0}
        return found | {"items": await _shown(db, org, side, found["items"])}


async def top_for_each_need(ctx: Ctx, org: UUID, needs: list[UUID], *, abroad: bool, most: int = 3) -> list[dict[str, Any]]:
    """The businesses that fit each of these needs best, for the buyer."""
    async with ctx.db.system() as db:
        rows = await db.all(f"select * from ({LIST}) x where x.place_ <= %(most)s order by x.need_id, x.place_", o=org, side="buyer", states=VIEWS["open"], need=None, needs=needs, abroad=abroad, most=most)  # noqa: S608
        return await _shown(db, org, "buyer", rows)


async def _shown(db: Db, org: UUID, side: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What this side may read of each match."""
    if rows:
        needs = {r["id"]: r for r in await db.all(f"select {SHOWN} from business_needs n where n.id = any(%(i)s)", i=list({r["need_id"] for r in rows}))}  # noqa: S608
        offers = {r["id"]: r for r in await db.all("select id, kind, name, price_from::float8 as price_from, currency, price_unit, minimum_order, lead_time_days, slug from match_source where id = any(%(i)s)", i=[r["offer_id"] for r in rows])}
        others = {r["id"]: r for r in await db.all("""select o.id, o.name, o.country_code, o.verification_level, o.verified_on, o.caution_note as caution, c.slug from organisations o left join public_companies c on c.id = o.id where o.id = any(%(i)s)""",
                                                   i=list({r["seller_org" if side == "buyer" else "buyer_org"] for r in rows}))}
        talks = {(r["from_org"], r["to_org"]): r for r in await db.all("select distinct on (least(from_org, to_org), greatest(from_org, to_org)) id, from_org, to_org, status, purpose from connections where %(o)s in (from_org, to_org) and status in ('pending','accepted') and (from_org = any(%(i)s) or to_org = any(%(i)s)) order by least(from_org, to_org), greatest(from_org, to_org), status", o=org, i=list(others))}
    out: list[dict[str, Any]] = []
    for r in rows:
        other = r["seller_org" if side == "buyer" else "buyer_org"]
        if r["offer_id"] not in offers:
            continue
        talk = talks.get((org, other)) or talks.get((other, org))
        out.append({"id": r["id"], "side": side, "need": needs[r["need_id"]], "offer": offers[r["offer_id"]], "other": others[other], "points": r["points"], "closeness": r["closeness"], "near": r["near"], "same_town": r["same_town"] and side == "buyer", "state": r[f"{side}_state"], "created_at": r["created_at"],
                    "reasons": [{k: v for k, v in x.items() if k != "side"} for x in r["reasons"] if x["side"] in ("both", side)], "connection": {"id": talk["id"], "status": talk["status"], "incoming": talk["to_org"] == org, "purpose": talk["purpose"]} if talk else None})
    return out


@router.post("/matches/{mid}/state")
async def answer(mid: UUID, body: AnswerIn, ctx: User):
    await ctx.feature("business_matching")
    async with ctx.db.system() as db:
        _, side = await _match(db, ctx, mid, body.organisation_id)
        column = "buyer_state" if side == "buyer" else "seller_state"
        await db.run(f"update business_matches set {column} = %(s)s where id = %(m)s and not (%(s)s = 'seen' and {column} <> 'new')", s=body.state, m=mid)  # noqa: S608
    return {"ok": True}


@router.put("/matches/{mid}/feedback")
async def feedback(mid: UUID, body: FeedbackIn, ctx: User):
    await ctx.feature("business_matching")
    async with ctx.db.system() as db:
        m, _ = await _match(db, ctx, mid, body.organisation_id)
        await db.run("""insert into match_feedback (match_id, organisation_id, user_id, helpful, reason, note, points, rules_version) values (%(m)s, %(o)s, %(u)s, %(h)s, %(r)s, %(n)s, %(p)s, %(v)s)
            on conflict (match_id, organisation_id) do update set user_id = excluded.user_id, helpful = excluded.helpful, reason = excluded.reason, note = excluded.note, points = excluded.points, rules_version = excluded.rules_version, created_at = now()""",
                     m=mid, o=body.organisation_id, u=ctx.uid, h=body.helpful, r=None if body.helpful else body.reason, n=body.note, p=m["points"], v=m["rules_version"])
    return {"ok": True}


@router.post("/matches/{mid}/connect", status_code=201)
async def connect(mid: UUID, body: WriteIn, ctx: User):
    """Asks the other business to talk. Nothing private is shared: messages open only when they accept."""
    await ctx.feature("business_matching")
    async with ctx.db.system() as db:
        m, side = await _match(db, ctx, mid, body.organisation_id)
        if m["state"] != "open":
            raise conflict("match_gone", "This match has ended. The need was met, or the offer is no longer there.")
        other = await db.one("select id, name, country_code, international from organisations where id = %(o)s and status = 'active'", o=m["seller_org" if side == "buyer" else "buyer_org"])
        if not other:
            raise not_found("This business")
    row = await ask(ctx, ConnectIn(from_org=body.organisation_id, to_org=other["id"], purpose=body.message), other=other, match=mid)
    async with ctx.db.system() as db:
        await db.run(f"update business_matches set {side}_state = 'saved' where id = %(m)s", m=mid)  # noqa: S608
    await ctx.db.run("insert into deal_stages (connection_id, organisation_id, stage, updated_by) values (%(c)s, %(o)s, 'contacted', %(u)s) on conflict do nothing", c=row["id"], o=body.organisation_id, u=ctx.uid)
    return row


# ---------- From the first word to a deal ----------
@router.get("/organisations/{org}/deals")
async def deals(org: UUID, ctx: User):
    """Every open or accepted conversation with a business, with the step that this side keeps for itself."""
    await ctx.require(org, "network.request")
    rows = await ctx.db.all("""select c.id, c.from_org, c.to_org, c.status, c.match_id, c.purpose, c.created_at, coalesce(d.stage, 'contacted') as stage, coalesce(d.note, '') as note, d.next_step_on, d.updated_at
        from connections c left join deal_stages d on d.connection_id = c.id and d.organisation_id = %(o)s where %(o)s in (c.from_org, c.to_org) and c.status in ('pending','accepted') order by coalesce(d.updated_at, c.created_at) desc limit 500""", o=org)
    async with ctx.db.system() as db:
        names = {r["id"]: r for r in await db.all("select o.id, o.name, o.country_code, o.verification_level from organisations o where o.id = any(%(i)s)", i=list({x for r in rows for x in (r["from_org"], r["to_org"])}))}
    for r in rows:
        r["incoming"] = r["to_org"] == org
        r["other"] = names[r["from_org"] if r["incoming"] else r["to_org"]]
    return rows


@router.put("/organisations/{org}/deals/{cid}")
async def stage(org: UUID, cid: UUID, body: StageIn, ctx: User):
    await ctx.require(org, "network.request")
    c = await ctx.db.one("select status from connections where id = %(c)s and %(o)s in (from_org, to_org)", c=cid, o=org)
    if not c:
        raise not_found("This conversation")
    if c["status"] != "accepted" and body.stage in ("in_discussion", "negotiating", "won"):
        raise conflict("not_accepted", "The other business has not accepted your request yet.")
    await ctx.db.run("""insert into deal_stages (connection_id, organisation_id, stage, note, next_step_on, updated_by) values (%(c)s, %(o)s, %(s)s, %(n)s, %(d)s, %(u)s)
        on conflict (connection_id, organisation_id) do update set stage = excluded.stage, note = excluded.note, next_step_on = excluded.next_step_on, updated_by = excluded.updated_by, updated_at = now()""", c=cid, o=org, s=body.stage, n=body.note, d=body.next_step_on, u=ctx.uid)
    await ctx.audit("deal.stage", org=org, target=("connection", cid), changes={"stage": body.stage})
    return {"ok": True}


# ---------- Businesses that you don't want to hear from ----------
@router.get("/organisations/{org}/blocks")
async def blocked(org: UUID, ctx: User):
    await ctx.require(org, "network.request")
    ids = [r["blocked_org"] for r in await ctx.db.all("select blocked_org from organisation_blocks where organisation_id = %(o)s", o=org)]
    async with ctx.db.system() as db:
        return await db.all("select id, name, country_code from organisations where id = any(%(i)s) order by name", i=ids)


@router.put("/organisations/{org}/blocks/{other}")
async def block(org: UUID, other: UUID, ctx: User):
    """They are not told. Open requests between the two end, and no new match or request is made."""
    await ctx.require(org, "network.request")
    async with ctx.db.system() as db:
        if org == other or not await db.val("select 1 from organisations where id = %(i)s", i=other):
            raise not_found("This business")
    await ctx.db.run("insert into organisation_blocks (organisation_id, blocked_org, created_by) values (%(o)s, %(b)s, %(u)s) on conflict do nothing", o=org, b=other, u=ctx.uid)
    async with ctx.db.system() as db:
        await db.run("""update connections set status = case when from_org = %(o)s then 'withdrawn' else 'declined' end, decided_by = %(u)s, decided_at = now()
            where status = 'pending' and ((from_org = %(o)s and to_org = %(b)s) or (from_org = %(b)s and to_org = %(o)s))""", o=org, b=other, u=ctx.uid)
    await ctx.audit("organisation.blocked", org=org, target=("organisation", other))
    return {"ok": True}


@router.delete("/organisations/{org}/blocks/{other}")
async def unblock(org: UUID, other: UUID, ctx: User):
    await ctx.require(org, "network.request")
    await ctx.db.run("delete from organisation_blocks where organisation_id = %(o)s and blocked_org = %(b)s", o=org, b=other)
    await ctx.audit("organisation.unblocked", org=org, target=("organisation", other))
    return {"ok": True}

"""Buying, stopping and paying for a plan, and the payments desk of the admin panel."""
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field, StringConstraints

from .. import payments, paystack
from ..config import settings
from ..context import Ctx, User
from ..errors import conflict, not_found
from .common import In, Page, Reason, Short, Size

router = APIRouter(tags=["payments"])
desk = APIRouter(prefix="/admin/payments", tags=["admin"])


class BuyIn(In):
    plan_code: Short
    interval: Literal["month", "year"]
    renew: bool
    total_minor: int = Field(gt=0)  # the price the person saw. If it is not today's price, nothing is started


class CancelIn(In):
    money_back: bool = False


class PayIn(In):
    keep_card: bool = False


async def _buy(ctx: Ctx, body: BuyIn, org: UUID | None) -> dict[str, Any]:
    await ctx.limit("pay", 20, 3600)
    url = await payments.buy(ctx.db, ctx.user, org, body.plan_code, body.interval, body.renew, body.total_minor)
    await ctx.audit("plan.checkout", org=org, target=("plan", body.plan_code), changes=body.model_dump())
    return {"url": url}


async def _cancel(ctx: Ctx, body: CancelIn, org: UUID | None) -> dict[str, Any]:
    out = await payments.cancel(ctx.db, org, None if org else ctx.uid, body.money_back, ctx.uid)
    await ctx.audit("plan.cancelled", org=org, target=("organisation" if org else "user", org or ctx.uid), changes={**body.model_dump(), **out})
    return out


async def _resume(ctx: Ctx, org: UUID | None) -> dict[str, Any]:
    await payments.resume(ctx.db, org, None if org else ctx.uid)
    await ctx.audit("plan.continued", org=org, target=("organisation" if org else "user", org or ctx.uid))
    return {"ok": True}


async def _drop_card(ctx: Ctx, org: UUID | None) -> dict[str, Any]:
    await payments.drop_card(ctx.db, org, None if org else ctx.uid)
    await ctx.audit("card.removed", org=org, target=("organisation" if org else "user", org or ctx.uid))
    return {"ok": True}


# ---------- A person ----------
@router.get("/me/plan")
async def my_plan(ctx: User):
    sub = await ctx.db.one("select plan_code, starts_at, ends_at, origin from subscriptions where user_id = %(u)s and status = 'active' and (ends_at is null or ends_at > now())", u=ctx.uid)
    code = sub["plan_code"] if sub else "explorer"
    return {"plan": await ctx.db.one("select * from subscription_plans where code = %(c)s", c=code), "subscription": sub, "limits": await ctx.db.all("select key, value, label from plan_entitlements where plan_code = %(c)s and (key <> 'video_uploads' or %(v)s) order by label", c=code, v=settings().videos_enabled),
            "payments_open": bool(await ctx.db.val("select enabled from feature_flags where key = 'billing'")), "pay": await payments.state(ctx.db, None, ctx.uid)}


@router.post("/me/plan/checkout")
async def my_checkout(body: BuyIn, ctx: User):
    return await _buy(ctx, body, None)


@router.post("/me/plan/cancel")
async def my_cancel(body: CancelIn, ctx: User):
    return await _cancel(ctx, body, None)


@router.post("/me/plan/continue")
async def my_continue(ctx: User):
    return await _resume(ctx, None)


@router.delete("/me/plan/card")
async def my_card(ctx: User):
    return await _drop_card(ctx, None)


# ---------- An organisation. Its plan is shown by GET /organisations/{org}/billing ----------
@router.post("/organisations/{org}/plan/checkout")
async def org_checkout(org: UUID, body: BuyIn, ctx: User):
    await ctx.require(org, "billing.manage")
    return await _buy(ctx, body, org)


@router.post("/organisations/{org}/plan/cancel")
async def org_cancel(org: UUID, body: CancelIn, ctx: User):
    await ctx.require(org, "billing.manage")
    return await _cancel(ctx, body, org)


@router.post("/organisations/{org}/plan/continue")
async def org_continue(org: UUID, ctx: User):
    await ctx.require(org, "billing.manage")
    return await _resume(ctx, org)


@router.delete("/organisations/{org}/plan/card")
async def org_card(org: UUID, ctx: User):
    await ctx.require(org, "billing.manage")
    return await _drop_card(ctx, org)


# ---------- Both ----------
@router.post("/invoices/{iid}/pay")
async def pay(iid: UUID, body: PayIn, ctx: User):
    inv = await ctx.db.one("select user_id, organisation_id from invoices where id = %(i)s", i=iid)  # row-level security decides who may see it
    if not inv or (inv["user_id"] and inv["user_id"] != ctx.uid):
        raise not_found("This invoice")
    if inv["organisation_id"]:
        await ctx.require(inv["organisation_id"], "billing.manage")
    await ctx.limit("pay", 20, 3600)
    url = await payments.pay_invoice(ctx.db, ctx.user, iid, body.keep_card)
    await ctx.audit("invoice.pay_started", org=inv["organisation_id"], target=("invoice", iid))
    return {"url": url}


Reference = Annotated[str, StringConstraints(pattern=r"^afx-[0-9a-f]{32}$")]


@router.get("/payments/{reference}")
async def came_back(reference: Reference, ctx: User):
    """The page people return to after paying. It asks Paystack itself, so it is right even before Paystack's message arrives."""
    async def read() -> dict[str, Any]:
        p = await ctx.db.one("select p.status, p.failure, p.purpose, p.amount_minor, p.currency, p.invoice_id, p.organisation_id, p.user_id, p.problem is not null as waits, p.settled, p.checkout_url, p.test, l.name as plan, i.status as invoice_status from payments p left join subscription_plans l on l.code = p.plan_code left join invoices i on i.id = p.invoice_id where p.reference = %(r)s", r=reference)
        if not p or (p["user_id"] and p["user_id"] != ctx.uid) or (p["organisation_id"] and not await ctx.can(p["organisation_id"], "billing.read")):
            raise not_found("This payment")
        return p
    p = await read()
    if p["status"] == "started" and settings().payments_ready:
        await ctx.limit("payment_look", 60, 300)
        try:
            async with ctx.db.away():
                tx = await paystack.verify(reference)
        except paystack.Unsure:
            tx = None
        if tx:
            await payments.settle(ctx.db, reference, tx)
            p = await read()
            p["refused"] = p["status"] == "started" and tx.get("status") == "abandoned"
    if not p["invoice_status"]:  # still a draft, so only staff can open it
        p["invoice_id"] = None
    return p


# ---------- Staff ----------
ROW = """select p.id, p.reference, p.test, p.purpose, p.origin, p.status, p.failure, p.amount_minor, p.received_minor, p.fee_minor, p.currency, p.channel, p.problem, p.dispute, p.dispute_due, p.settled, p.paid_at, p.created_at, p.invoice_id, i.number as invoice, l.name as plan, coalesce(o.name, u.display_name) as holder,
    (select coalesce(sum(r.amount_minor), 0)::bigint from refunds r where r.payment_id = p.id and r.status <> 'failed') as returned_minor, exists (select 1 from refunds r where r.payment_id = p.id and r.status in ('failed','needs_attention') and not exists (select 1 from refunds n where n.payment_id = p.id and n.created_at > r.created_at)) as refund_stuck"""
FROM = "from payments p left join invoices i on i.id = p.invoice_id left join subscription_plans l on l.code = p.plan_code left join organisations o on o.id = p.organisation_id left join users u on u.id = p.user_id"
STUCK = "exists (select 1 from refunds r where r.payment_id = p.id and r.status in ('failed','needs_attention') and not exists (select 1 from refunds n where n.payment_id = p.id and n.created_at > r.created_at))"
LOOK = f"(p.problem is not null or p.dispute = 'open' or {STUCK})"


@desk.get("")
async def listing(ctx: User, show: Literal["look", "paid", "open", "failed", "returned"] | None = None, q: str | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("finance.read")
    s = settings()
    async with ctx.db.system() as db:
        data = await db.page(f"""{ROW}, count(*) over() as total_ {FROM} where (%(s)s::text is null or case %(s)s when 'look' then {LOOK} when 'paid' then p.status = 'paid' when 'open' then p.status = 'started' when 'failed' then p.status in ('failed','abandoned') else exists (select 1 from refunds r where r.payment_id = p.id) end)
            and (%(q)s::text is null or p.reference = %(q)s or i.number ilike '%%' || %(q)s || '%%' or coalesce(o.name, u.display_name) ilike '%%' || %(q)s || '%%') order by p.created_at desc""", page, size, s=show, q=q or None)  # noqa: S608 - fixed texts
        sums = await db.one("""select coalesce(sum(received_minor), 0)::bigint as received_minor, coalesce(sum(fee_minor), 0)::bigint as fee_minor, count(*) as n, (select coalesce(sum(amount_minor), 0)::bigint from refunds where status <> 'failed' and created_at >= date_trunc('month', now() at time zone 'Africa/Johannesburg') at time zone 'Africa/Johannesburg') as returned_minor
            from payments where status = 'paid' and paid_at >= date_trunc('month', now() at time zone 'Africa/Johannesburg') at time zone 'Africa/Johannesburg'""")
        look = await db.val(f"select count(*) from payments p where {LOOK}")  # noqa: S608
        plans = await db.all("select * from subscription_plans where price_minor > 0 order by sort")
        on = await db.val("select enabled from feature_flags where key = 'billing'")
    return {**data, "sums": sums, "look": look, "setup": {"key": bool(s.paystack_secret_key), "webhook": bool(s.paystack_webhook_secret), "test": s.payments_test, "ready": s.payments_ready, "production": s.environment == "production", "address": f"{s.api_url}/webhooks/paystack", "on": bool(on), "sold": [p["name"] for p in plans if payments.can_sell(p)], "not_sold": [p["name"] for p in plans if not payments.can_sell(p)]}}


@desk.get("/{pid}")
async def one(pid: UUID, ctx: User):
    await ctx.require_staff("finance.read")
    async with ctx.db.system() as db:
        p = await db.one(f"{ROW}, p.provider_id, p.organisation_id, p.user_id, p.subscription_id, s.status as plan_status, b.display_name as started_by {FROM} left join subscriptions s on s.id = p.subscription_id left join users b on b.id = p.started_by where p.id = %(p)s", p=pid)  # noqa: S608
        if not p:
            raise not_found("This payment")
        refunds = await db.all("select r.id, r.amount_minor, r.reason, r.kind, r.status, r.failure, r.created_at, r.credit_note_id, i.number as credit_note, u.display_name as asked_by from refunds r left join invoices i on i.id = r.credit_note_id left join users u on u.id = r.asked_by where r.payment_id = %(p)s order by r.created_at", p=pid)
        history = await db.all("select a.action, a.reason, a.created_at, u.display_name as actor from audit_logs a left join users u on u.id = a.actor_id where a.target_type = 'payment' and a.target_id = %(p)s order by a.id", p=str(pid))
    return {**p, "refunds": refunds, "history": history, "left_minor": (p["received_minor"] or 0) - p["returned_minor"]}


class RefundIn(In):
    amount_minor: int | None = Field(None, gt=0)
    end_plan: bool = False
    outside: bool = False  # the money already went back in Paystack itself; only the books are corrected
    note: Reason


@desk.post("/{pid}/refund", status_code=201)
async def refund(pid: UUID, body: RefundIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    ctx.require_recent_sign_in()
    if not body.outside and not settings().payments_ready:
        raise conflict("payments_not_ready", "Paystack is not connected, so no money can go back from here.")
    r = await payments.give_back(ctx.db, pid, body.amount_minor, body.note, ctx.uid, "outside" if body.outside else "staff", body.end_plan)
    await ctx.audit("payment.refunded", target=("payment", pid), changes={"amount_minor": r["amount_minor"], "outside": body.outside, "end_plan": body.end_plan}, reason=body.note)
    return {"id": r["id"], "amount_minor": r["amount_minor"]}


@desk.post("/{pid}/refunds/{rid}/again")
async def again(pid: UUID, rid: UUID, ctx: User):
    """A refund that failed goes in the queue once more, with a new reference. Its credit note stays."""
    await ctx.require_staff("invoices.manage")
    ctx.require_recent_sign_in()
    if not await payments.again(ctx.db, pid, rid, ctx.uid):
        raise conflict("not_failed", "Only a refund that failed can be sent again.")
    await ctx.audit("payment.refund_again", target=("payment", pid))
    return {"ok": True}


class DoneIn(In):
    note: Reason


@desk.post("/{pid}/solved")
async def solved(pid: UUID, body: DoneIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        if not await db.run("update payments set problem = null where id = %(p)s and problem is not null", p=pid):
            raise conflict("no_problem", "Nothing is waiting here.")
    await ctx.audit("payment.solved", target=("payment", pid), reason=body.note)
    return {"ok": True}


@desk.post("/{pid}/look")
async def look(pid: UUID, ctx: User):
    """Asks Paystack now, instead of waiting for the worker."""
    await ctx.require_staff("invoices.manage")
    ref = await ctx.db.val("select reference from payments where id = %(p)s", p=pid)
    if not ref:
        raise not_found("This payment")
    try:
        async with ctx.db.away():
            tx = await paystack.verify(ref)
        p = await payments.settle(ctx.db, ref, tx)
    except paystack.Unsure as e:
        raise payments.UNAVAILABLE from e
    return {"status": p and p["status"]}

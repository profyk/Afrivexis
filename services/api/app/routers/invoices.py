"""Invoices for members, and the invoice desk of the admin panel. Only roles that may see money open the desk."""
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import EmailStr, Field, StringConstraints, field_validator

from .. import invoices, payments
from ..config import settings
from ..context import Ctx, User
from ..errors import conflict, invalid, not_found
from ..notify import security_mail
from .common import In, Page, Reason, Short, Size

router = APIRouter(tags=["invoices"])
desk = APIRouter(prefix="/admin/invoices", tags=["admin"])

Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=400)]
VatNumber = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9 -]{5,20}$")]
LIST = "select i.id, i.kind, i.number, case when i.status = 'issued' and i.kind = 'invoice' and i.due_on < (now() at time zone 'Africa/Johannesburg')::date then 'overdue' else i.status end as status, i.issued_on, i.due_on, i.paid_on, i.currency, i.total_minor, i.credited_minor, i.lines -> 0 ->> 'description' as what, i.created_at"


# ---------- Members ----------
class ProfileIn(In):
    name: Short
    address: Address
    vat_number: VatNumber | None = None
    email: EmailStr | None = None
    reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


async def _mine(ctx: Ctx, page: int, size: int, *, org: UUID | None = None) -> dict[str, Any]:
    who = {"o": org, "u": None if org else ctx.uid}
    data = await ctx.db.page(LIST + ", count(*) over() as total_ from invoices i where i.status <> 'draft' and (i.organisation_id = %(o)s or i.user_id = %(u)s) order by i.issued_on desc, i.created_at desc", page, size, **who)
    return {**data, "details": await ctx.db.one("select name, address, vat_number, email, reference from billing_profiles where organisation_id = %(o)s or user_id = %(u)s", **who)}


async def _save(ctx: Ctx, body: ProfileIn, *, org: UUID | None = None) -> dict[str, Any]:
    key = "organisation_id" if org else "user_id"
    async with ctx.db.system() as db:
        await db.run(f"""insert into billing_profiles ({key}, name, address, vat_number, email, reference, updated_by) values (%(k)s, %(n)s, %(a)s, %(v)s, %(e)s, %(r)s, %(u)s)
            on conflict ({key}) do update set name = excluded.name, address = excluded.address, vat_number = excluded.vat_number, email = excluded.email, reference = excluded.reference, updated_by = excluded.updated_by""",  # noqa: S608 - one of two fixed names
                     k=org or ctx.uid, n=body.name, a=body.address, v=body.vat_number, e=body.email, r=body.reference or None, u=ctx.uid)
    await ctx.audit("billing.details_changed", org=org, target=("organisation" if org else "user", org or ctx.uid))
    return {"ok": True}


@router.get("/organisations/{org}/invoices")
async def org_invoices(org: UUID, ctx: User, page: Page = 1, size: Size = 20):
    await ctx.require(org, "billing.read")
    return await _mine(ctx, page, size, org=org)


@router.put("/organisations/{org}/invoice-details")
async def org_details(org: UUID, body: ProfileIn, ctx: User):
    await ctx.require(org, "billing.manage")
    return await _save(ctx, body, org=org)


@router.get("/me/invoices")
async def my_invoices(ctx: User, page: Page = 1, size: Size = 20):
    return await _mine(ctx, page, size)


@router.put("/me/invoice-details")
async def my_details(body: ProfileIn, ctx: User):
    return await _save(ctx, body)


async def _one(ctx: Ctx, iid: UUID) -> dict[str, Any]:
    """Row-level security decides who may read it: the member, their finance people, and staff who may see money."""
    inv = await ctx.db.one("select * from invoices where id = %(i)s", i=iid)
    if not inv:
        raise not_found("This invoice")
    return inv


@router.get("/invoices/{iid}")
async def one(iid: UUID, ctx: User):
    inv = await _one(ctx, iid)
    mine = inv["user_id"] == ctx.uid or bool(inv["organisation_id"] and await ctx.can(inv["organisation_id"], "billing.manage"))
    return {**await invoices.view(ctx.db, inv), "organisation_id": inv["organisation_id"], "pay_online": mine and payments.payable(inv), "for_plan": bool(inv["subscription_id"]), "test": settings().payments_test}


@router.get("/invoices/{iid}/pdf")
async def one_pdf(iid: UUID, ctx: User):
    await ctx.limit("invoice_pdf", 60, 300)
    name, data = await invoices.pdf(ctx.db, await _one(ctx, iid))
    return Response(data, media_type="application/pdf", headers={"content-disposition": f'attachment; filename="{name}"', "cache-control": "no-store"})


# ---------- Staff ----------
Optional = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None


class CompanyIn(In):
    legal_name: Optional = None
    registration_number: Optional = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None
    email: EmailStr | None = None
    phone: Optional = None
    vat_number: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^4\d{9}$")] | None = None
    vat_rate: float = Field(15, gt=0, lt=100)
    bank_name: Optional = None
    bank_account_name: Optional = None
    bank_account_number: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9 ]{5,24}$")] | None = None
    bank_branch_code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")] | None = None
    bank_swift: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{6}[A-Za-z0-9]{2}([A-Za-z0-9]{3})?$")] | None = None
    payment_days: int = Field(7, ge=0, le=90)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @field_validator("*", mode="before")
    @classmethod
    def empty(cls, v: Any) -> Any:
        return None if v == "" else v


@desk.get("/company")
async def company(ctx: User):
    await ctx.require_staff("finance.read", "billing.details")
    d, vat = await invoices.rules(ctx.db)
    return {"details": {k: v for k, v in d.items() if k not in ("id", "updated_by")}, "vat": vat, "missing": invoices.missing(d, vat)}


@desk.put("/company")
async def set_company(body: CompanyIn, ctx: User):
    """The bank account of every future invoice. Only the owner may change it, after confirming who they are, and hears about it by email."""
    await ctx.require_staff("billing.details")
    ctx.require_recent_sign_in()
    old, _ = await invoices.rules(ctx.db)
    new = {k: v or None if isinstance(v, str) else v for k, v in body.model_dump().items()}
    async with ctx.db.system() as db:
        await db.update("billing_details", {"id": True}, new | {"updated_by": ctx.uid})
        await db.run("update billing_details set updated_at = now()")
    changed = [k for k, v in new.items() if (float(old[k]) if k == "vat_rate" else old[k]) != v]
    await ctx.audit("billing.company_changed", target=("setting", "billing_details"), changes={"fields": changed})  # names only: the numbers don't belong in the audit record
    if any(k.startswith("bank_") for k in changed):
        await security_mail(ctx.db, ctx.uid, "The bank details on your invoices changed", "Someone signed in as you changed the bank account that members pay into.", "/account/security")
    return {"ok": True}


@desk.get("")
async def listing(ctx: User, status: Literal["draft", "open", "overdue", "paid", "credited", "credit_notes"] | None = None, q: str | None = None, page: Page = 1, size: Size = 30):
    await ctx.require_staff("finance.read")
    async with ctx.db.system() as db:
        data = await db.page(LIST + """, i.source, i.hold, i.sent_count, coalesce(i.buyer ->> 'name', o.name, u.display_name) as holder, count(*) over() as total_ from invoices i left join organisations o on o.id = i.organisation_id left join users u on u.id = i.user_id
            where (%(s)s::text is null or case %(s)s when 'credit_notes' then i.kind = 'credit_note' when 'open' then i.kind = 'invoice' and i.status = 'issued' when 'overdue' then i.kind = 'invoice' and i.status = 'issued' and i.due_on < %(d)s else i.status = %(s)s end)
              and (%(q)s::text is null or i.number ilike '%%' || %(q)s || '%%' or coalesce(i.buyer ->> 'name', o.name, u.display_name) ilike '%%' || %(q)s || '%%') order by (i.status = 'draft') desc, i.issued_on desc nulls first, i.created_at desc""", page, size, s=status, q=q or None, d=invoices.today())
        sums = await db.all("""select currency, coalesce(sum(total_minor - credited_minor) filter (where status = 'issued'), 0)::bigint as open_minor, coalesce(sum(total_minor - credited_minor) filter (where status = 'issued' and due_on < %(d)s), 0)::bigint as overdue_minor,
            coalesce(sum(total_minor - credited_minor) filter (where status = 'paid' and paid_on >= date_trunc('month', %(d)s::date)), 0)::bigint as paid_minor from invoices where kind = 'invoice' and status in ('issued','paid') group by currency order by currency""", d=invoices.today())
    d, vat = await invoices.rules(ctx.db)
    return {**data, "sums": sums, "missing": invoices.missing(d, vat)}


@desk.get("/{iid}")
async def staff_one(iid: UUID, ctx: User):
    await ctx.require_staff("finance.read")
    inv = await _one(ctx, iid)
    d, vat = await invoices.rules(ctx.db)
    async with ctx.db.system() as db:
        payment = await db.val("select id from payments where invoice_id = %(i)s and status = 'paid' order by settled desc limit 1", i=iid)
        history = await db.all("select a.action, a.reason, a.created_at, u.display_name as actor from audit_logs a left join users u on u.id = a.actor_id where a.target_type = 'invoice' and a.target_id = %(i)s order by a.id", i=str(iid))
        emails = await db.all("select t.name, e.status, e.created_at, e.sent_at from email_outbox e left join email_templates t on t.key = e.template where e.invoice_id = %(i)s order by e.created_at", i=iid)
    draft = inv["status"] == "draft"
    return {"paper": await invoices.view(ctx.db, inv), "payment": payment, "blockers": invoices.blockers(inv, d, vat, await invoices.buyer(ctx.db, inv)) if draft else [], "history": history, "emails": emails,
            "row": {k: inv[k] for k in ("id", "kind", "status", "source", "hold", "organisation_id", "user_id", "currency", "lines", "period_start", "period_end", "vat_mode", "vat_reason", "total_minor", "credited_minor", "paid_how", "paid_reference", "sent_count")}}


class LineIn(In):
    description: Short
    quantity: int = Field(1, ge=1, le=10000)
    unit_minor: int = Field(ge=0, le=1_000_000_000)


class DraftIn(In):
    currency: Literal["ZAR", "USD", "EUR", "GBP"] = "ZAR"
    lines: list[LineIn] = Field(min_length=1, max_length=30)
    period_start: date | None = None
    period_end: date | None = None
    vat_mode: Literal["standard", "zero"] = "standard"
    vat_reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None

    def row(self) -> dict[str, Any]:
        if bool(self.period_start) != bool(self.period_end) or (self.period_start and self.period_end and self.period_end < self.period_start):
            raise invalid("period_end", "Give both dates, with the last day after the first.")
        if self.vat_mode == "zero" and not self.vat_reason:
            raise invalid("vat_reason", "Say why no VAT is charged. It stands on the invoice.")
        lines = [{**x.model_dump(), "amount_minor": x.quantity * x.unit_minor} for x in self.lines]
        return {"currency": self.currency, "lines": invoices.lines_json(lines), "period_start": self.period_start, "period_end": self.period_end, "vat_mode": self.vat_mode, "vat_reason": self.vat_reason if self.vat_mode == "zero" else None}


class NewIn(DraftIn):
    organisation_id: UUID


@desk.post("", status_code=201)
async def add(body: NewIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        if not await db.val("select 1 from organisations where id = %(o)s and status <> 'closed'", o=body.organisation_id):
            raise not_found("This organisation")
        row = await db.insert("invoices", organisation_id=body.organisation_id, created_by=ctx.uid, **body.row())
    await ctx.audit("invoice.drafted", org=body.organisation_id, target=("invoice", row["id"]))
    return row


@desk.post("/from-plan/{sid}", status_code=201)
async def add_for_plan(sid: UUID, ctx: User):
    """A draft for the plan someone has now, at its agreed price and for the current period."""
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        s = await db.one(invoices.PLANS + " where s.id = %(s)s and s.status = 'active'", s=sid)
        if not s:
            raise not_found("This plan")
        line, first, end = invoices.plan_line(s, int(await db.val("select value ->> 'yearly_months_free' from system_settings where key = 'pricing'") or 0), invoices.today())
        if await db.val("select 1 from invoices where subscription_id = %(s)s and period_start = %(p)s and kind = 'invoice' and status <> 'credited'", s=sid, p=first):
            raise conflict("already_there", "There is already an invoice for this plan and period.")
        row = await db.insert("invoices", subscription_id=sid, organisation_id=s["organisation_id"], user_id=s["user_id"], currency=s["currency"], lines=invoices.lines_json([line]), period_start=first, period_end=end, created_by=ctx.uid)
    await ctx.audit("invoice.drafted", org=s["organisation_id"], target=("invoice", row["id"]))
    return row


async def _draft(ctx: Ctx, iid: UUID) -> dict[str, Any]:
    """Call inside `ctx.db.system()`."""
    inv = await invoices.lock(ctx.db, iid)
    if not inv:
        raise not_found("This invoice")
    if inv["status"] != "draft":
        raise conflict("not_a_draft", "This invoice was sent, so it can’t change. Make a credit note instead.")
    return inv


@desk.put("/{iid}")
async def change(iid: UUID, body: DraftIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        inv = await _draft(ctx, iid)
        values = body.row()
        if inv["source"] == "automatic":  # the period says which month was billed, so the same month is not billed twice
            values |= {"period_start": inv["period_start"], "period_end": inv["period_end"]}
        await db.update("invoices", {"id": iid}, values)
    await ctx.audit("invoice.changed", org=inv["organisation_id"], target=("invoice", iid))
    return {"ok": True}


@desk.delete("/{iid}")
async def drop(iid: UUID, ctx: User):
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        inv = await _draft(ctx, iid)
        if inv["source"] == "automatic" and await db.val("select 1 from subscriptions where id = %(s)s and status = 'active'", s=inv["subscription_id"]):
            raise conflict("comes_back", "This draft belongs to a plan that is being paid for, so it would come back. End the plan first, or send it.")
        await db.run("delete from invoices where id = %(i)s", i=iid)
    await ctx.audit("invoice.draft_deleted", org=inv["organisation_id"], target=("invoice", iid))
    return {"ok": True}


@desk.post("/{iid}/send")
async def send(iid: UUID, ctx: User):
    """The first time it gives the invoice its number. After that it sends the same invoice again."""
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        inv = await invoices.lock(db, iid)
        if not inv:
            raise not_found("This invoice")
        if inv["status"] == "draft":
            inv = await invoices.issue(db, iid, ctx.uid)
            action = "invoice.sent"
        elif inv["status"] == "credited":
            raise conflict("cancelled", "This invoice was cancelled. Send its credit note instead.")
        else:
            await ctx.limit("invoice_again", 30, 3600)
            await invoices.send(db, inv)
            action = "invoice.sent_again"
    await ctx.audit(action, org=inv["organisation_id"], target=("invoice", iid), changes={"number": inv["number"]})
    return {"number": inv["number"]}


class PaidIn(In):
    paid_on: date
    how: Literal["bank_transfer", "card", "other"] = "bank_transfer"
    reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


@desk.post("/{iid}/paid")
async def paid(iid: UUID, body: PaidIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    if body.paid_on > invoices.today():
        raise invalid("paid_on", "Choose today or an earlier day.")
    inv = await invoices.mark_paid(ctx.db, iid, body.paid_on, body.how, body.reference or None, ctx.uid)
    await ctx.audit("invoice.paid", org=inv["organisation_id"], target=("invoice", iid), changes=body.model_dump(mode="json"))
    return {"ok": True}


class WhyIn(In):
    note: Reason


@desk.post("/{iid}/not-paid")
async def not_paid(iid: UUID, body: WhyIn, ctx: User):
    """Takes back a payment that was recorded by mistake."""
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        if await db.val("select 1 from payments where invoice_id = %(i)s and status = 'paid'", i=iid):
            raise conflict("paid_online", "This invoice was paid online, so the money is there. To give it back, open the payment and choose Refund.")
        inv = await db.one("update invoices set status = 'issued', paid_on = null, paid_how = null, paid_reference = null, paid_by = null where id = %(i)s and status = 'paid' returning organisation_id", i=iid)
        if not inv:
            raise conflict("not_paid", "No payment is recorded for this invoice.")
    await ctx.audit("invoice.payment_taken_back", org=inv["organisation_id"], target=("invoice", iid), reason=body.note)
    return {"ok": True}


class CreditIn(In):
    amount_minor: int | None = Field(None, gt=0)
    note: Reason


@desk.post("/{iid}/credit", status_code=201)
async def credit(iid: UUID, body: CreditIn, ctx: User):
    await ctx.require_staff("invoices.manage")
    async with ctx.db.system() as db:
        if (p := await db.one("select * from payments where invoice_id = %(i)s and status = 'paid' and settled", i=iid)) and await payments.unreturned(db, p):
            raise conflict("paid_online", "This invoice was paid online. Open the payment and choose Refund: that makes the credit note and sends the money back.")
    row = await invoices.credit(ctx.db, iid, body.amount_minor, body.note, ctx.uid)
    await ctx.audit("invoice.credited", org=row["organisation_id"], target=("invoice", iid), changes={"credit_note": row["number"], "amount_minor": row["total_minor"]}, reason=body.note)
    return {"id": row["id"], "number": row["number"]}

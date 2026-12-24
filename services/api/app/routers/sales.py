"""A merchant's invoices to its own clients, its client list, and the invoices it received from other merchants."""
import csv
import io
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import EmailStr, Field, StringConstraints, field_validator

from .. import sales
from ..context import Ctx, User
from ..errors import conflict, invalid, not_found
from ..invoices import lines_json, today
from ..notify import notify_org, security_mail
from .common import In, Page, Reason, Short, Size

router = APIRouter(tags=["client invoices"])


def text(size: int) -> Any:
    return Annotated[str, StringConstraints(strip_whitespace=True, max_length=size)] | None


Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Cents = Annotated[int, Field(ge=0, le=10**12)]
SHOW = {"draft": "i.status = 'draft'", "open": "i.kind = 'invoice' and i.status = 'issued'", "overdue": "i.kind = 'invoice' and i.status = 'issued' and i.due_on < %(d)s", "paid": "i.status = 'paid'", "credited": "i.status = 'credited'", "credit_notes": "i.kind = 'credit_note'"}
ROW = """select i.id, i.kind, i.number, case when i.status = 'issued' and i.kind = 'invoice' then case when i.due_on < %(d)s then 'overdue' when i.paid_minor > 0 then 'part_paid' else 'issued' end else i.status end as status, i.issued_on, i.due_on, i.currency,
    i.total_minor, i.credited_minor, i.paid_minor, i.lines -> 0 ->> 'description' as what, i.created_at, count(*) over() as total_"""


class Blank(In):
    @field_validator("*", mode="before")
    @classmethod
    def empty(cls, v: Any) -> Any:
        return None if isinstance(v, str) and not v.strip() else v


# ---------- The merchant's own details ----------
class DetailsIn(Blank):
    legal_name: Short
    registration_number: text(60) = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=400)]
    email: EmailStr | None = None
    phone: text(40) = None
    vat_registered: bool
    vat_number: text(30) = None
    vat_rate: float = Field(15, gt=0, lt=100)
    prices_include_vat: bool = False
    currency: Currency = "ZAR"
    bank_name: text(100) = None
    bank_account_name: text(200) = None
    bank_account_number: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9 ]{5,40}$")] | None = None
    bank_branch_code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9 -]{3,15}$")] | None = None
    bank_swift: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{6}[A-Za-z0-9]{2}([A-Za-z0-9]{3})?$")] | None = None
    other_payment: text(300) = None
    payment_days: int = Field(30, ge=0, le=120)
    note: text(500) = None
    prefix: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9]{1,8}$")] = "INV"


async def _open(ctx: Ctx, org: UUID, perm: str = "sales.read") -> None:
    await ctx.feature("client_invoices")
    await ctx.require(org, perm)


@router.get("/organisations/{org}/sales/details")
async def get_details(org: UUID, ctx: User):
    await _open(ctx, org)
    d = await sales.details(ctx.db, org)
    async with ctx.db.system() as db:
        o = await db.one("select o.name, o.registration_number, o.country_code, o.verification_level, c.currency from organisations o join country_config c on c.code = o.country_code where o.id = %(o)s", o=org)
    assert o
    skip = ("organisation_id", "updated_by", "updated_at", "country_code", "trading_name")
    return {"details": {k: v for k, v in d.items() if k not in skip} if d else None, "start": {"legal_name": o["name"], "registration_number": o["registration_number"], "payment_days": 30, "prefix": "INV", "currency": o["currency"], "vat_rate": 15 if o["country_code"] == "ZA" else None}, "country_code": o["country_code"], "can_email": o["verification_level"] > 0}


@router.put("/organisations/{org}/sales/details")
async def set_details(org: UUID, body: DetailsIn, ctx: User):
    """These stand on every new invoice. A changed bank account is a common way to steal, so it needs a fresh sign-in and every Owner hears about it."""
    await _open(ctx, org, "sales.details")
    old = await sales.details(ctx.db, org)
    async with ctx.db.system() as db:
        country = await db.val("select country_code from organisations where id = %(o)s", o=org)
    if body.vat_registered and not body.vat_number:
        raise invalid("vat_number", "Give your VAT number, or say that you are not registered.")
    if body.vat_registered and country == "ZA" and not (len(body.vat_number or "") == 10 and (body.vat_number or "").isdigit() and (body.vat_number or "")[0] == "4"):
        raise invalid("vat_number", "A South African VAT number has ten digits and starts with 4.")
    if not body.other_payment and not (body.bank_name and body.bank_account_name and body.bank_account_number):
        raise invalid("bank_name", "Give your bank account, or another way for clients to pay.")
    new = body.model_dump()
    changed = [k for k, v in new.items() if not old or (float(old[k]) if k == "vat_rate" else old[k]) != v]
    bank = any(k.startswith("bank_") or k == "other_payment" for k in changed)
    if bank:
        ctx.require_recent_sign_in()
    async with ctx.db.system() as db:
        cols = [*new, "updated_by"]
        await db.run(f"insert into sales_details (organisation_id, {', '.join(cols)}) values (%(o)s, {', '.join(f'%({c})s' for c in cols)}) on conflict (organisation_id) do update set {', '.join(f'{c} = excluded.{c}' for c in cols)}", o=org, updated_by=ctx.uid, **new)  # noqa: S608 - names come from the model above
    await ctx.audit("sales.details_changed", org=org, target=("organisation", org), changes={"fields": changed})  # names only
    if bank and old:
        await security_mail(ctx.db, ctx.uid, "The bank details on your invoices changed", "Someone signed in as you changed how your clients pay you.", f"/orgs/{org}/sales/details")
        await notify_org(ctx.db, org, "owners.manage", "account", "The bank details on your invoices changed", f"{ctx.user['display_name']} changed how your clients pay you. If you did not expect this, look at it now.", f"/orgs/{org}/sales/details", skip=ctx.uid)
    return {"ok": True}


# ---------- Clients ----------
class ClientIn(Blank):
    name: Short
    email: EmailStr | None = None
    address: text(400) = None
    vat_number: text(30) = None
    registration_number: text(60) = None


@router.get("/organisations/{org}/sales/clients")
async def clients(org: UUID, ctx: User):
    await _open(ctx, org)
    return await ctx.db.all("""select c.id, c.name, c.email, c.address, c.vat_number, c.registration_number, (select count(*) from sales_invoices i where i.client_id = c.id and i.kind = 'invoice') as invoices
        from sales_clients c where c.organisation_id = %(o)s order by lower(c.name) limit 1000""", o=org)


@router.post("/organisations/{org}/sales/clients", status_code=201)
async def add_client(org: UUID, body: ClientIn, ctx: User):
    await _open(ctx, org, "sales.manage")
    await ctx.limit("sales_client", 200, 86400)
    async with ctx.db.system() as db:
        return await db.insert("sales_clients", organisation_id=org, **body.model_dump())


@router.put("/organisations/{org}/sales/clients/{cid}")
async def set_client(org: UUID, cid: UUID, body: ClientIn, ctx: User):
    await _open(ctx, org, "sales.manage")
    async with ctx.db.system() as db:
        if not await db.update("sales_clients", {"id": cid, "organisation_id": org}, body.model_dump()):
            raise not_found("This client")
    return {"ok": True}


@router.delete("/organisations/{org}/sales/clients/{cid}")
async def drop_client(org: UUID, cid: UUID, ctx: User):
    await _open(ctx, org, "sales.manage")
    async with ctx.db.system() as db:
        if await db.val("select 1 from sales_invoices where client_id = %(c)s and organisation_id = %(o)s and status = 'draft'", c=cid, o=org):
            raise conflict("has_draft", "This client is on a draft invoice. Delete the draft first.")
        if not await db.run("delete from sales_clients where id = %(c)s and organisation_id = %(o)s", c=cid, o=org):
            raise not_found("This client")
    return {"ok": True}


# ---------- Invoices ----------
class LineIn(In):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    quantity: Decimal = Field(Decimal(1), gt=0, le=1_000_000, max_digits=10, decimal_places=3)
    unit_minor: Cents
    vat: Literal["standard", "zero", "exempt"] = "standard"


class InvoiceIn(Blank):
    client_id: UUID
    project_id: UUID | None = None
    currency: Currency = "ZAR"
    reference: text(60) = None
    note: text(500) = None
    lines: list[LineIn] = Field(min_length=1, max_length=60)


async def _values(ctx: Ctx, org: UUID, body: InvoiceIn) -> dict[str, Any]:
    async with ctx.db.system() as db:
        if not await db.val("select 1 from sales_clients where id = %(c)s and organisation_id = %(o)s", c=body.client_id, o=org):
            raise invalid("client_id", "Choose a client from your list.")
        # Only a job whose dates both sides agreed connects to the client's account. Otherwise anyone could put an invoice in front of any business here.
        job = await db.one("select client_org from projects where id = %(p)s and contractor_org = %(o)s and rules_accepted_at is not null", p=body.project_id, o=org) if body.project_id else None
    if body.project_id and not job:
        raise invalid("project_id", "Agree the dates of this job with the client first.")
    lines = [sales.line(x.description, x.quantity, x.unit_minor, x.vat) for x in body.lines]
    if sum(x["amount_minor"] for x in lines) > 10**13:
        raise invalid("lines", "This amount is too high.")
    return {**body.model_dump(exclude={"lines"}), "client_org": job["client_org"] if job else None, "lines": lines_json(lines)}


async def _received(ctx: Ctx, org: UUID, page: int, size: int) -> dict[str, Any]:
    return await ctx.db.page(ROW + ", i.seller ->> 'trading_name' as who from sales_invoices i where i.client_org = %(o)s and i.status <> 'draft' order by i.issued_on desc, i.created_at desc", page, size, o=org, d=today())


@router.get("/organisations/{org}/sales/received")
async def received(org: UUID, ctx: User, page: Page = 1, size: Size = 30):
    await _open(ctx, org)
    return await _received(ctx, org, page, size)


@router.get("/organisations/{org}/sales/jobs")
async def jobs(org: UUID, ctx: User):
    """Agreed jobs this merchant works on, to start an invoice from."""
    await _open(ctx, org, "sales.manage")
    async with ctx.db.system() as db:
        return await db.all("""select p.id, p.ref, p.title, p.client_name, p.value, p.currency, p.client_org is not null as on_afrivexis, exists (select 1 from sales_invoices i where i.project_id = p.id and i.kind = 'invoice' and i.status <> 'credited') as invoiced
            from projects p where p.contractor_org = %(o)s and p.rules_accepted_at is not null order by p.created_at desc limit 200""", o=org)


@router.get("/organisations/{org}/sales/export")
async def export(org: UUID, ctx: User, year: Annotated[int, Field(ge=2020, le=2100)]):
    """All sent invoices and credit notes of one year, for the bookkeeper."""
    await _open(ctx, org)
    await ctx.limit("sales_export", 20, 3600)
    rows = await ctx.db.all("select kind, number, issued_on, due_on, buyer ->> 'name' as client, buyer ->> 'vat_number' as client_vat, reference, currency, net_minor, vat_minor, total_minor, credited_minor, paid_minor, status from sales_invoices where organisation_id = %(o)s and status <> 'draft' and extract(year from issued_on) = %(y)s order by issued_on, created_at", o=org, y=year)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Kind", "Number", "Date", "Pay by", "Client", "Client VAT number", "Client reference", "Currency", "Without VAT", "VAT", "Total", "Credited", "Paid", "Status"])
    for r in rows:
        sign = -1 if r["kind"] == "credit_note" else 1
        w.writerow([_cell(x) for x in (r["kind"].replace("_", " ").capitalize(), r["number"], r["issued_on"], r["due_on"], r["client"], r["client_vat"], r["reference"], r["currency"])] + [f"{Decimal(sign * r[k]) / 100:.2f}" for k in ("net_minor", "vat_minor", "total_minor")] + [f"{Decimal(r[k]) / 100:.2f}" for k in ("credited_minor", "paid_minor")] + [r["status"]])
    return Response("\ufeff" + out.getvalue(), media_type="text/csv", headers={"content-disposition": f'attachment; filename="invoices-{year}.csv"', "cache-control": "no-store"})


def _cell(v: Any) -> str:
    """A cell that starts like a formula could run when a spreadsheet opens it."""
    s = "" if v is None else str(v)
    return f"'{s}" if s[:1] in "=+-@\t\r" and s else s


@router.get("/organisations/{org}/sales")
async def listing(org: UUID, ctx: User, status: Literal["draft", "open", "overdue", "paid", "credited", "credit_notes"] | None = None, q: Annotated[str, StringConstraints(max_length=100)] | None = None, project: UUID | None = None, page: Page = 1, size: Size = 30):
    await _open(ctx, org)
    data = await ctx.db.page(ROW + f""", coalesce(i.buyer ->> 'name', c.name) as who from sales_invoices i left join sales_clients c on c.id = i.client_id where i.organisation_id = %(o)s and {SHOW[status] if status else 'true'} and (%(p)s::uuid is null or i.project_id = %(p)s)
        and (%(q)s::text is null or strpos(lower(coalesce(i.number, '') || ' ' || coalesce(i.buyer ->> 'name', c.name)), lower(%(q)s)) > 0) order by (i.status = 'draft') desc, i.issued_on desc nulls first, i.created_at desc""", page, size, o=org, d=today(), q=q or None, p=project)  # noqa: S608 - from the fixed list above
    totals = await ctx.db.all("""select currency, coalesce(sum(total_minor - credited_minor - paid_minor) filter (where status = 'issued'), 0)::bigint as open_minor, coalesce(sum(total_minor - credited_minor - paid_minor) filter (where status = 'issued' and due_on < %(d)s), 0)::bigint as overdue_minor,
        coalesce(sum((select sum(amount_minor) from sales_payments p where p.invoice_id = i.id and p.paid_on >= date_trunc('month', %(d)s::date))), 0)::bigint as paid_minor from sales_invoices i where organisation_id = %(o)s and kind = 'invoice' and status <> 'draft' group by currency order by currency""", o=org, d=today())
    return {**data, "sums": totals, "ready": await ctx.db.val("select 1 from sales_details where organisation_id = %(o)s", o=org) is not None}


@router.post("/organisations/{org}/sales", status_code=201)
async def create(org: UUID, body: InvoiceIn, ctx: User):
    await _open(ctx, org, "sales.manage")
    await ctx.limit("sales_draft", 300, 86400)
    values = await _values(ctx, org, body)
    async with ctx.db.system() as db:
        row = await db.insert("sales_invoices", organisation_id=org, created_by=ctx.uid, **values)
    await ctx.audit("sales.drafted", org=org, target=("client_invoice", row["id"]))
    return row


async def _one(ctx: Ctx, iid: UUID, perm: str = "sales.read") -> tuple[dict[str, Any], bool]:
    """The invoice, and whether this person works for the merchant who made it. A client only reads what was sent to it."""
    await ctx.feature("client_invoices")
    async with ctx.db.system() as db:
        inv = await db.one("select * from sales_invoices where id = %(i)s", i=iid)
    if inv and await ctx.can(inv["organisation_id"], "sales.read"):
        await ctx.require(inv["organisation_id"], perm)
        return inv, True
    if inv and perm == "sales.read" and inv["client_org"] and inv["status"] != "draft" and await ctx.can(inv["client_org"], "sales.read"):
        return inv, False
    raise not_found("This invoice")


@router.get("/client-invoices/{iid}")
async def one(iid: UUID, ctx: User):
    inv, own = await _one(ctx, iid)
    paper = await sales.view(ctx.db, inv)
    if not own:
        async with ctx.db.system() as db:
            paper["credit_notes"] = [c for c in paper["credit_notes"] if await db.val("select client_org = %(c)s from sales_invoices where id = %(i)s", c=inv["client_org"], i=c["id"])]
        return {"own": False, "paper": paper}
    async with ctx.db.system() as db:
        d, to = await sales.details(db, inv["organisation_id"]), await db.one("select email from sales_clients where id = %(c)s", c=inv["client_id"]) or {}
        email = to.get("email") or (inv["buyer"] or {}).get("email")
        payments = await db.all("select p.id, p.paid_on, p.amount_minor, p.how, p.reference, u.display_name as by from sales_payments p left join users u on u.id = p.created_by where p.invoice_id = %(i)s order by p.paid_on, p.created_at", i=iid)
        emails = await db.all("select t.name, e.status, coalesce(e.sent_at, e.created_at) as at from email_outbox e left join email_templates t on t.key = e.template where e.sales_invoice_id = %(i)s order by e.created_at", i=iid)
        job = await db.one("select id, ref, title from projects where id = %(p)s", p=inv["project_id"])
    keep = ("id", "kind", "status", "client_id", "project_id", "currency", "reference", "note", "lines", "total_minor", "credited_minor", "paid_minor", "sent_count", "reminded_at")
    return {"own": True, "paper": paper, "row": {k: inv[k] for k in keep}, "email": email, "no_email": await sales.why_no_email(ctx.db, inv, email), "on_afrivexis": inv["client_org"] is not None, "payments": payments, "emails": emails, "job": job,
            "blockers": sales.blockers(inv, d, await sales.buyer(ctx.db, inv)) if inv["status"] == "draft" else []}


@router.get("/client-invoices/{iid}/pdf")
async def one_pdf(iid: UUID, ctx: User):
    await ctx.limit("invoice_pdf", 60, 300)
    inv, _ = await _one(ctx, iid)
    name, data = await sales.pdf(ctx.db, inv)
    return Response(data, media_type="application/pdf", headers={"content-disposition": f'attachment; filename="{name}"', "cache-control": "no-store"})


@router.put("/client-invoices/{iid}")
async def change(iid: UUID, body: InvoiceIn, ctx: User):
    inv, _ = await _one(ctx, iid, "sales.manage")
    values = await _values(ctx, inv["organisation_id"], body)
    async with ctx.db.system() as db:
        if (await sales.lock(db, iid))["status"] != "draft":
            raise conflict("not_a_draft", "A sent invoice can’t change. Make a credit note instead.")
        await db.update("sales_invoices", {"id": iid}, values)
    return {"ok": True}


@router.delete("/client-invoices/{iid}")
async def drop(iid: UUID, ctx: User):
    inv, _ = await _one(ctx, iid, "sales.manage")
    async with ctx.db.system() as db:
        if not await db.run("delete from sales_invoices where id = %(i)s and status = 'draft'", i=iid):
            raise conflict("not_a_draft", "A sent invoice can’t be deleted. Make a credit note instead.")
    await ctx.audit("sales.draft_deleted", org=inv["organisation_id"], target=("client_invoice", iid))
    return {"ok": True}


class SendIn(In):
    email: bool = True  # false: the merchant sends the PDF itself, for example by WhatsApp


@router.post("/client-invoices/{iid}/send")
async def send(iid: UUID, body: SendIn, ctx: User):
    """Gives a draft its number and sends it. For one that was already sent, sends it again."""
    inv, _ = await _one(ctx, iid, "sales.manage")
    await ctx.limit("sales_send", 100, 3600)
    if inv["status"] == "draft":
        inv = await sales.issue(ctx.db, iid, ctx.uid, email=body.email)
        await ctx.audit("sales.sent", org=inv["organisation_id"], target=("client_invoice", iid), changes={"number": inv["number"], "email": body.email})
    elif body.email:
        await _again(ctx, inv, "client_credit_note" if inv["kind"] == "credit_note" else "client_paid" if inv["status"] == "paid" else "client_invoice")
    return {"number": inv["number"]}


async def _again(ctx: Ctx, inv: dict[str, Any], key: str) -> None:
    if inv["status"] == "credited":
        raise conflict("cancelled", "This invoice is cancelled.")
    async with ctx.db.system() as db:
        to = await db.val("select email from sales_clients where id = %(c)s", c=inv["client_id"]) or inv["buyer"]["email"]
    if why := await sales.why_no_email(ctx.db, inv, to):
        raise conflict("no_email", why)
    await sales.tell(ctx.db, inv, key, email=True)
    await ctx.audit("sales.reminded" if key == "client_reminder" else "sales.sent_again", org=inv["organisation_id"], target=("client_invoice", inv["id"]))


@router.post("/client-invoices/{iid}/remind")
async def remind(iid: UUID, ctx: User):
    """A friendly reminder, at most once in three days, so nobody is flooded."""
    await _one(ctx, iid, "sales.manage")
    async with ctx.db.system() as db:
        inv = await sales.lock(db, iid)
        if inv["kind"] != "invoice" or inv["status"] != "issued":
            raise conflict("not_open", "This invoice is not waiting for a payment.")
        if inv["reminded_at"] and await db.val("select %(t)s > now() - interval '3 days'", t=inv["reminded_at"]):
            raise conflict("too_soon", "You sent a reminder less than three days ago. Give them a little time.")
        await db.run("update sales_invoices set reminded_at = now() where id = %(i)s", i=iid)
    await _again(ctx, inv, "client_reminder")
    return {"ok": True}


class PaymentIn(Blank):
    paid_on: date
    amount_minor: int | None = Field(None, gt=0, le=10**13)  # nothing: all that is left
    how: Literal["bank_transfer", "cash", "card", "other"] = "bank_transfer"
    reference: text(120) = None
    thank: bool = False


@router.post("/client-invoices/{iid}/payments", status_code=201)
async def pay(iid: UUID, body: PaymentIn, ctx: User):
    await _one(ctx, iid, "sales.manage")
    if body.paid_on > today():
        raise invalid("paid_on", "This day is still to come.")
    async with ctx.db.system() as db:
        inv = await sales.lock(db, iid)
        left = inv["total_minor"] - inv["credited_minor"] - inv["paid_minor"]
        if inv["kind"] != "invoice" or inv["status"] != "issued":
            raise conflict("not_open", "This invoice is not waiting for a payment.")
        amount = body.amount_minor or left
        if amount > left:
            raise invalid("amount", f"Only {sales.cash(left, inv['currency'])} is still open.")
        await db.insert("sales_payments", invoice_id=iid, organisation_id=inv["organisation_id"], paid_on=body.paid_on, amount_minor=amount, how=body.how, reference=body.reference, created_by=ctx.uid)
        inv = await sales.settle(db, iid)
    await ctx.audit("sales.payment", org=inv["organisation_id"], target=("client_invoice", iid))
    if body.thank and inv["status"] == "paid":
        await _again(ctx, inv, "client_paid")
    return {"status": inv["status"]}


@router.delete("/client-invoices/{iid}/payments/{pid}")
async def unpay(iid: UUID, pid: UUID, ctx: User):
    """For a payment that was recorded by mistake."""
    inv, _ = await _one(ctx, iid, "sales.manage")
    async with ctx.db.system() as db:
        await sales.lock(db, iid)
        if not await db.run("delete from sales_payments where id = %(p)s and invoice_id = %(i)s", p=pid, i=iid):
            raise not_found("This payment")
        await sales.settle(db, iid)
    await ctx.audit("sales.payment_removed", org=inv["organisation_id"], target=("client_invoice", iid))
    return {"ok": True}


class CreditIn(In):
    amount_minor: int | None = Field(None, gt=0, le=10**13)
    reason: Reason
    email: bool = True


@router.post("/client-invoices/{iid}/credit", status_code=201)
async def credit(iid: UUID, body: CreditIn, ctx: User):
    inv, _ = await _one(ctx, iid, "sales.manage")
    row = await sales.credit(ctx.db, iid, body.amount_minor, body.reason, ctx.uid, email=body.email)
    await ctx.audit("sales.credited", org=inv["organisation_id"], target=("client_invoice", iid), changes={"credit_note": row["number"]})
    return {"id": row["id"], "number": row["number"]}

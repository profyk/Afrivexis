"""Invoices and credit notes. A draft can change; once sent, it is frozen and only a credit note corrects it.

Members pay online (payments.py calls `mark_paid`), or into the bank account on the invoice, and then staff record it."""
from __future__ import annotations

import asyncio
import base64
import logging
from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from . import mail
from .batch import Faults, each
from .config import settings
from .db import Db, transaction
from .errors import conflict
from .notify import notify, notify_org

log = logging.getLogger("afrivexis.invoices")
HOME = ZoneInfo("Africa/Johannesburg")
FULL_INVOICE_OVER = 500_000  # R5,000 in cents. Above it, SARS wants the buyer's name, address and VAT number too
NEEDED = {"legal_name": "the registered company name", "registration_number": "the company registration number", "address": "the company address", "bank_name": "the bank", "bank_account_name": "the name on the bank account", "bank_account_number": "the bank account number", "bank_branch_code": "the bank branch code"}
SELLER = (*NEEDED, "email", "phone", "vat_number", "bank_swift", "note")
SIGNS = {"ZAR": "R", "USD": "US$", "EUR": "€", "GBP": "£"}


def today() -> date:
    return datetime.now(HOME).date()


def nice(d: date | None) -> str:
    return f"{d.day} {d:%B %Y}" if d else ""


def short(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def cash(minor: int, currency: str) -> str:
    return f"{SIGNS.get(currency, currency + ' ')}{minor / 100:,.2f}"


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def share(amount: int, top: Any, bottom: Any) -> int:
    """amount × top ÷ bottom, rounded to the nearest cent, half a cent upwards. Rates are kept in hundredths, so no fractions are lost."""
    a, t, b = amount, round(top * 100), round(bottom * 100)
    return (2 * a * t + b) // (2 * b)


def amounts(lines: list[dict[str, Any]], rule: str, rate: Any, mode: str) -> dict[str, int]:
    total = sum(x["amount_minor"] for x in lines)
    if mode == "zero" or rule not in ("included", "excluded"):
        return {"net_minor": total, "vat_minor": 0, "total_minor": total}
    if rule == "included":
        vat = share(total, rate, 100 + rate)
        return {"net_minor": total - vat, "vat_minor": vat, "total_minor": total}
    vat = share(total, rate, 100)
    return {"net_minor": total, "vat_minor": vat, "total_minor": total + vat}


async def rules(db: Db) -> tuple[dict[str, Any], str]:
    """The company details and the decision about VAT."""
    async with db.system():
        d = await db.one("select * from billing_details")
        assert d
        return d, await db.val("select value ->> 'vat' from system_settings where key = 'pricing'") or "undecided"


def missing(d: dict[str, Any], vat: str) -> list[str]:
    out = [text for k, text in NEEDED.items() if not d[k]]
    if vat == "undecided":
        out.append("a decision about VAT, on the plans page")
    elif vat != "not_registered" and not d["vat_number"]:
        out.append("the VAT number")
    return out


async def buyer(db: Db, inv: dict[str, Any]) -> dict[str, Any]:
    async with db.system():
        p = await db.one("select * from billing_profiles where organisation_id = %(o)s or user_id = %(u)s", o=inv["organisation_id"], u=inv["user_id"]) or {}
        who = await db.one("""select o.name, o.registration_number, c.code as country_code, c.name as country from organisations o join country_config c on c.code = o.country_code where o.id = %(o)s
            union all select u.display_name, null, c.code, c.name from users u left join user_profiles x on x.user_id = u.id left join country_config c on c.code = x.country_code where u.id = %(u)s""", o=inv["organisation_id"], u=inv["user_id"])
    assert who
    return {"name": p.get("name") or who["name"], "address": p.get("address"), "vat_number": p.get("vat_number"), "reference": p.get("reference"), "registration_number": who["registration_number"], "country_code": who["country_code"], "country": who["country"]}


def blockers(inv: dict[str, Any], details: dict[str, Any], vat: str, to: dict[str, Any]) -> list[str]:
    """What still stops this draft from being sent."""
    out = [f"Still needed: {x}." for x in missing(details, vat)]
    total = amounts(inv["lines"], vat, details["vat_rate"], inv["vat_mode"])["total_minor"]
    if total <= 0:
        out.append("Enter an amount.")
    if vat in ("included", "excluded"):
        if inv["currency"] != "ZAR" and inv["vat_mode"] == "standard":
            out.append("A tax invoice with VAT must be in rand. Use rand, or zero-rate it if your accountant agrees.")
        elif total > FULL_INVOICE_OVER and not to["address"]:
            out.append("Above R5,000 a tax invoice needs the buyer’s address. The member adds it under Invoices.")
    return out


# ---------- What the page and the PDF both show ----------
async def view(db: Db, inv: dict[str, Any]) -> dict[str, Any]:
    draft, cur, note = inv["status"] == "draft", inv["currency"], inv["kind"] == "credit_note"
    details, vat = await rules(db)
    if draft:
        rate = details["vat_rate"]
        s, b, rule = {k: details[k] for k in SELLER}, await buyer(db, inv), vat
        sums = amounts(inv["lines"], rule, rate, inv["vat_mode"])
    else:
        s, b, rule, rate, sums = inv["seller"], inv["buyer"], inv["vat_rule"], inv["vat_rate"], inv
    async with db.system():
        original = await db.one("select number, issued_on from invoices where id = %(i)s", i=inv["credits"]) if note else None
        credit = await db.all("select id, number, total_minor, reason, issued_on from invoices where credits = %(i)s order by created_at", i=inv["id"])
    registered = rule in ("included", "excluded")
    due = 0 if note else sums["total_minor"] - inv["credited_minor"]
    totals = [["Total without VAT", sums["net_minor"]], [f"VAT at {0 if inv['vat_mode'] == 'zero' else float(rate):g}%", sums["vat_minor"]]] if registered else []
    after = [["Credited", -inv["credited_minor"]], ["Left to pay" if inv["status"] == "issued" else "After credit", due]] if inv["credited_minor"] else []
    empty = "[not filled in yet]"
    name = s["legal_name"] or f"Registered company name {empty}"
    notes = []
    if rule == "not_registered":
        notes.append("We are not registered for VAT, so no VAT is charged.")
    elif rule == "undecided":
        notes.append("VAT is not decided yet, so it is left out of this draft.")
    if inv["vat_mode"] == "zero":
        notes.append(f"Zero-rated: {inv['vat_reason']}")
    if note:
        notes.append(f"Reason: {inv['reason']}")
    if s.get("note"):
        notes.append(s["note"])
    status = inv["status"]
    late = status == "issued" and not note and inv["due_on"] and inv["due_on"] < today()
    return {
        "id": inv["id"], "kind": inv["kind"], "number": inv["number"], "status": "overdue" if late else status, "title": "Credit note" if note else "Tax invoice" if registered else "Invoice",
        "stamp": "Draft" if draft else None if note else {"paid": "Paid", "credited": "Cancelled"}.get(status), "issued_on": inv["issued_on"], "due_on": inv["due_on"], "paid_on": inv["paid_on"], "sent_at": inv["sent_at"],
        "facts": [[k, v] for k, v in (("Number", inv["number"] or "Given when it is sent"), ("Date", nice(inv["issued_on"]) or "The day it is sent"), ("Pay by", None if note else nice(inv["due_on"]) or f"{details['payment_days']} days later"),
                                      ("Paid on", nice(inv["paid_on"])), ("For invoice", original and f"{original['number']}, {nice(original['issued_on'])}"), ("Period", inv["period_start"] and f"{short(inv['period_start'])} to {short(inv['period_end'])}"), ("Your reference", b.get("reference"))) if v],
        "seller": {"name": name, "lines": [x for x in ("Trading as Afrivexis" if name.lower() != "afrivexis" else None, f"Registration number {s['registration_number'] or empty}", f"VAT number {s['vat_number'] or empty}" if registered else None, s["address"] or f"Address {empty}", s["email"], s["phone"]) if x]},
        "buyer": {"name": b["name"], "lines": [x for x in (b["address"], b["country"] if b["country_code"] != "ZA" else None, f"Registration number {b['registration_number']}" if b["registration_number"] else None, f"VAT number {b['vat_number']}" if b["vat_number"] else None) if x]},
        "lines": [{"description": x["description"], "quantity": x["quantity"], "unit": cash(x["unit_minor"], cur), "amount": cash(x["amount_minor"], cur)} for x in inv["lines"]],
        "amounts_note": {"included": "Amounts include VAT", "excluded": "Amounts are without VAT"}.get(rule) if inv["vat_mode"] == "standard" else None,
        "totals": [[k, cash(v, cur)] for k, v in totals], "total": ["Total credited" if note else "Total", cash(sums["total_minor"], cur)], "after": [[k, cash(v, cur).replace(f"{SIGNS.get(cur, cur + ' ')}-", f"-{SIGNS.get(cur, cur + ' ')}")] for k, v in after],
        "pay": [[k, v] for k, v in (("Bank", s["bank_name"] or empty), ("Account name", s["bank_account_name"] or empty), ("Account number", s["bank_account_number"] or empty), ("Branch code", s["bank_branch_code"] or empty), ("SWIFT", s["bank_swift"]), ("Reference", inv["number"] or "The invoice number")) if v] if not note and status in ("draft", "issued") else None,
        "brand": {"name": "Afrivexis", "line": "Connecting Africa to Opportunity", "ours": True}, "pay_note": ("Open this invoice in your account to pay by card or from your bank. Or transfer the money" if settings().payments_ready and cur.strip() == "ZAR" else "Pay by bank transfer") + " and use the reference below, so we can match your payment.",
        "safe_note": "Stay safe: if an email says our bank details have changed, do not pay. Sign in to Afrivexis and compare them with this invoice in your account.",
        "notes": notes, "credit_notes": [{**c, "total": cash(c.pop("total_minor"), cur)} for c in credit], "credits": inv["credits"],
    }


async def pdf(db: Db, inv: dict[str, Any]) -> tuple[str, bytes]:
    from .invoice_pdf import draw  # the drawing library is loaded only when someone needs a PDF
    v = await view(db, inv)
    return f"Afrivexis-{'credit-note' if inv['kind'] == 'credit_note' else 'invoice'}-{inv['number'] or 'draft'}.pdf", await asyncio.to_thread(draw, v)


async def attachment(db: Db, invoice_id: UUID | None, sales_id: UUID | None = None) -> dict[str, str]:
    """The PDF of our own invoice, or of one from a merchant to a client."""
    from . import sales
    try:
        inv = await db.one(f"select * from {'invoices' if invoice_id else 'sales_invoices'} where id = %(i)s", i=invoice_id or sales_id)  # noqa: S608 - one of two fixed names
        assert inv
        name, data = await (pdf if invoice_id else sales.pdf)(db, inv)
    except Exception as e:
        raise ValueError(f"The PDF could not be made: {type(e).__name__}") from e  # this email fails and is tried again; the others go on
    return {"filename": name, "content": base64.b64encode(data).decode()}


# ---------- Sending ----------
async def tell(db: Db, inv: dict[str, Any], key: str, title: str, words: dict[str, Any], *, attach: bool = True, link: str | None = None) -> None:
    """A notice in the account, and an email with the PDF to the address for invoices, or else to everyone who may see them."""
    path = link or f"/orgs/{inv['organisation_id']}/invoices/{inv['id']}" if inv["organisation_id"] else f"/account/invoices/{inv['id']}"
    async with db.system():
        if inv["organisation_id"]:
            await notify_org(db, inv["organisation_id"], "billing.read", "account", title, "", path, email=False)
        else:
            await notify(db, inv["user_id"], "account", title, "", path, email=False)
        to = await db.all("select null::uuid as id, email, name from billing_profiles where (organisation_id = %(o)s or user_id = %(u)s) and email is not null", o=inv["organisation_id"], u=inv["user_id"]) or await db.all(
            """select u.id, u.email, u.display_name as name from users u where u.email is not null and u.status in ('active','suspended') and (u.id = %(u)s or exists (select 1 from organisation_members m join member_roles r on r.membership_id = m.id
                 join role_permissions p on p.role_code = r.role_code and p.permission_code = 'billing.read' where m.organisation_id = %(o)s and m.user_id = u.id and m.status = 'active'))""", o=inv["organisation_id"], u=inv["user_id"])
        for p in to:
            await mail.send_template(db, key, p["email"], {"name": p["name"], "number": inv["number"], **words}, link=path, user_id=p["id"] or inv["user_id"], stream="billing", invoice_id=inv["id"] if attach else None)
        if to and attach:
            await db.run("update invoices set sent_at = now(), sent_count = sent_count + 1 where id = %(i)s", i=inv["id"])


async def send(db: Db, inv: dict[str, Any]) -> None:
    cur = inv["currency"]
    if inv["kind"] == "credit_note":
        async with db.system():
            of = await db.val("select number from invoices where id = %(i)s", i=inv["credits"])
        await tell(db, inv, "credit_note", f"Credit note {inv['number']}", {"total": cash(inv["total_minor"], cur), "invoice": of, "reason": inv["reason"]})
    elif inv["status"] == "paid":
        await tell(db, inv, "invoice_paid", f"We received your payment for {inv['number']}", {"total": cash(inv["total_minor"] - inv["credited_minor"], cur), "date": nice(inv["paid_on"])})
    else:
        more = len(inv["lines"]) - 1
        await tell(db, inv, "invoice_issued", f"Your invoice {inv['number']}", {"what": inv["lines"][0]["description"] + (f" and {more} more" if more else ""), "total": cash(inv["total_minor"] - inv["credited_minor"], cur), "due": nice(inv["due_on"])})


async def lock(db: Db, iid: UUID) -> dict[str, Any] | None:
    return await db.one("select * from invoices where id = %(i)s for update", i=iid)


async def issue(db: Db, iid: UUID, by: UUID | None, quiet: bool = False) -> dict[str, Any]:
    """Gives the draft its number, freezes it and sends it. `quiet` leaves the email out, because the payment follows within minutes and brings its own."""
    async with db.system():
        inv = await lock(db, iid)
        if not inv or inv["status"] != "draft":
            raise conflict("not_a_draft", "This invoice was already sent.")
        details, vat = await rules(db)
        to = await buyer(db, inv)
        if stop := blockers(inv, details, vat, to):
            raise conflict("not_ready", " ".join(stop))
        day = today()
        row = await db.update("invoices", {"id": iid}, {
            **amounts(inv["lines"], vat, details["vat_rate"], inv["vat_mode"]), "vat_rule": vat, "vat_rate": details["vat_rate"], "seller": {k: details[k] for k in SELLER}, "buyer": to, "status": "issued", "hold": None, "issued_by": by,
            "issued_on": day, "due_on": day + timedelta(days=details["payment_days"]), "number": await db.val("select next_invoice_number('invoice', %(y)s)", y=day.year)})
        assert row
        # Someone who bought a plan online has paid before the invoice exists.
        paid = await db.one("select channel, paid_at, reference from payments where invoice_id = %(i)s and status = 'paid' and received_minor = %(t)s", i=iid, t=row["total_minor"])
        if paid:
            await db.run("update payments set problem = null where reference = %(r)s and problem like 'The plan is active%%'", r=paid["reference"])
            return await mark_paid(db, iid, paid["paid_at"].astimezone(HOME).date(), "card" if paid["channel"] == "card" else "online", paid["reference"], by)
        if not quiet:
            await send(db, row)
        return row


async def mark_paid(db: Db, iid: UUID, on: date, how: str, reference: str | None, by: UUID | None) -> dict[str, Any]:
    async with db.system():
        inv = await lock(db, iid)
        if not inv or inv["kind"] != "invoice" or inv["status"] != "issued":
            raise conflict("not_open", "This invoice is not waiting for a payment.")
        row = await db.update("invoices", {"id": iid}, {"status": "paid", "paid_on": on, "paid_how": how, "paid_reference": reference, "paid_by": by})
        assert row
        await send(db, row)
        return row


async def credit(db: Db, iid: UUID, amount: int | None, reason: str, by: UUID | None) -> dict[str, Any]:
    """A credit note for a part, or for all that is left. The parts always add up to the VAT of the invoice."""
    async with db.system():
        inv = await lock(db, iid)
        if not inv or inv["kind"] != "invoice" or inv["status"] not in ("issued", "paid"):
            raise conflict("not_open", "Only a sent invoice can get a credit note.")
        left = inv["total_minor"] - inv["credited_minor"]
        amount = amount or left
        if amount > left:
            raise conflict("too_much", f"At most {cash(left, inv['currency'])} can still be credited.")
        used = int(await db.val("select coalesce(sum(vat_minor), 0) from invoices where credits = %(i)s", i=iid))
        vat = inv["vat_minor"] - used if amount == left else min(share(amount, inv["vat_minor"], inv["total_minor"]), inv["vat_minor"] - used)
        day = today()
        row = await db.insert("invoices", "*", kind="credit_note", status="issued", credits=iid, reason=reason, user_id=inv["user_id"], organisation_id=inv["organisation_id"], subscription_id=inv["subscription_id"], currency=inv["currency"],
                              lines=lines_json([{"description": f"Credit for invoice {inv['number']}", "quantity": 1, "unit_minor": amount, "amount_minor": amount}]), vat_mode=inv["vat_mode"], vat_reason=inv["vat_reason"], vat_rate=inv["vat_rate"],
                              vat_rule="included" if inv["vat_rule"] == "excluded" else inv["vat_rule"], net_minor=amount - vat, vat_minor=vat, total_minor=amount, seller=inv["seller"], buyer=inv["buyer"],
                              number=await db.val("select next_invoice_number('credit_note', %(y)s)", y=day.year), issued_on=day, created_by=by, issued_by=by)
        await db.run("update invoices set credited_minor = credited_minor + %(a)s, status = case when credited_minor + %(a)s = total_minor then 'credited' else status end where id = %(i)s", a=amount, i=iid)
        await send(db, row)
        return row


def lines_json(lines: list[dict[str, Any]]) -> Any:
    from psycopg.types.json import Jsonb
    return Jsonb(lines)


# ---------- One invoice for each paid period ----------
def plan_line(s: dict[str, Any], free: int, on: date) -> tuple[dict[str, Any], date, date]:
    """The plan, its agreed price and the period that `on` falls in. A year costs twelve months without the free ones."""
    start, step = s["starts_at"].astimezone(HOME).date(), 12 if s["billing_interval"] == "year" else 1
    n = max(0, ((on.year - start.year) * 12 + on.month - start.month) // step)
    if n and add_months(start, n * step) > on:
        n -= 1
    first, end = add_months(start, n * step), add_months(start, (n + 1) * step) - timedelta(days=1)
    price = s["locked_price_minor"] if s["locked_price_minor"] is not None else s["price_minor"] or 0
    if step == 12 and s["plan_interval"] == "month":
        price *= 12 - free
    return {"description": f"{s['plan']} plan, {'one year' if step == 12 else 'one month'}", "quantity": 1, "unit_minor": price, "amount_minor": price}, first, end


PLANS = """select s.*, p.name as plan, p.price_minor, p.price_from, p.billing_interval as plan_interval, coalesce(s.locked_currency, p.currency) as currency, coalesce(o.country_code, 'ZA') as country_code
    from subscriptions s join subscription_plans p on p.code = s.plan_code left join organisations o on o.id = s.organisation_id"""


async def bill_plans() -> int:
    """Makes and sends the invoice for each new period of a bought plan. Plans that staff gave for free get none. If anything is unclear it stays a draft and waits for a person."""
    async with transaction() as db:
        if not await db.val("select enabled from feature_flags where key = 'billing'"):
            return 0
        free = int(await db.val("select value ->> 'yearly_months_free' from system_settings where key = 'pricing'") or 0)
        plans = await db.all(PLANS + " where s.status = 'active' and s.origin = 'payment' and s.starts_at <= now() and (s.ends_at is null or s.ends_at > now()) and coalesce(s.locked_price_minor, p.price_minor, 1) > 0 and coalesce(o.status, 'active') = 'active'")
        done = {(r["subscription_id"], r["period_start"]) for r in await db.all("select subscription_id, period_start from invoices where kind = 'invoice' and subscription_id = any(%(s)s)", s=[p["id"] for p in plans])}
    n, faults = 0, Faults()

    async def bill(db: Db, s: dict[str, Any]) -> None:
        nonlocal n
        line, first, end = plan_line(s, free, today())
        if (s["id"], first) in done:
            return
        inv = await db.insert("invoices", "*", source="automatic", subscription_id=s["id"], user_id=s["user_id"], organisation_id=s["organisation_id"], currency=s["currency"], lines=lines_json([line]), period_start=first, period_end=end)
        details, vat = await rules(db)
        stop = blockers(inv, details, vat, await buyer(db, inv))
        if s["price_from"] or s["price_minor"] is None or s["plan_interval"] == "custom":
            stop.insert(0, "This plan has a price by agreement. Check the amount.")
        if vat in ("included", "excluded") and s["country_code"] != "ZA":
            stop.insert(0, "The member is outside South Africa. Ask the accountant how to treat VAT.")
        if stop:
            await db.run("update invoices set hold = %(h)s where id = %(i)s", h=" ".join(dict.fromkeys(stop)), i=inv["id"])
        else:
            before = await db.val("select max(received_minor) from payments where subscription_id = %(s)s and status = 'paid'", s=s["id"])
            total = amounts(inv["lines"], vat, details["vat_rate"], inv["vat_mode"])["total_minor"]
            await issue(db, inv["id"], None, quiet=settings().payments_ready and s["auto_renew"] and bool(s["card_id"]) and total <= (before or 0))
        n += 1
    await each(faults, "plan", plans, bill)
    faults.report()
    return n

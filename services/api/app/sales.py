"""Invoices from merchants to their own clients. The merchant is the seller, uses its own details and is paid directly.
Afrivexis only draws and delivers the invoice. It never holds the money, and staff can't read these without an Owner's approval."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from . import mail
from .db import Db
from .errors import conflict
from .invoices import FULL_INVOICE_OVER, amounts, cash, lines_json, nice, share, today
from .notify import notify_org

SELLER = ("trading_name", "legal_name", "registration_number", "address", "email", "phone", "vat_number", "bank_name", "bank_account_name", "bank_account_number", "bank_branch_code", "bank_swift", "other_payment", "note")
VAT_WORDS = {"zero": "Zero-rated, VAT at 0%", "exempt": "Exempt from VAT"}
EMAILS_A_DAY = 50


def line(description: str, quantity: Decimal, unit_minor: int, vat: str) -> dict[str, Any]:
    return {"description": description, "quantity": str(quantity.normalize().__format__("f")), "unit_minor": unit_minor, "amount_minor": int((quantity * unit_minor).quantize(Decimal(1), ROUND_HALF_UP)), "vat": vat}


def sums(lines: list[dict[str, Any]], registered: bool, include: bool, rate: Any) -> dict[str, int]:
    """VAT counts only on the lines that carry it, for a shop that sells bread beside tools."""
    taxed = amounts([x for x in lines if x["vat"] == "standard"], ("included" if include else "excluded") if registered else "not_registered", rate, "standard")
    rest = sum(x["amount_minor"] for x in lines if x["vat"] != "standard")
    return {"net_minor": taxed["net_minor"] + rest, "vat_minor": taxed["vat_minor"], "total_minor": taxed["total_minor"] + rest}


async def details(db: Db, org: UUID) -> dict[str, Any] | None:
    async with db.system():
        return await db.one("select d.*, o.country_code, o.name as trading_name from sales_details d join organisations o on o.id = d.organisation_id where d.organisation_id = %(o)s", o=org)


async def buyer(db: Db, inv: dict[str, Any]) -> dict[str, Any]:
    async with db.system():
        c = await db.one("select name, email, address, vat_number, registration_number from sales_clients where id = %(c)s", c=inv["client_id"])
    assert c
    return c


def blockers(inv: dict[str, Any], d: dict[str, Any] | None, to: dict[str, Any]) -> list[str]:
    if not d:
        return ["Fill in your business details first."]
    out, total = [], sums(inv["lines"], d["vat_registered"], d["prices_include_vat"], d["vat_rate"])["total_minor"]
    if total <= 0:
        out.append("Enter an amount.")
    if d["vat_registered"] and d["country_code"] == "ZA":  # Value-Added Tax Act, section 20
        if inv["currency"] != "ZAR" and any(x["vat"] == "standard" for x in inv["lines"]):
            out.append("A tax invoice with VAT must be in rand. Use rand, or ask your accountant if the sale is zero-rated.")
        elif (inv["currency"] != "ZAR" or total > FULL_INVOICE_OVER) and not to["address"]:
            out.append("Above R5,000 a tax invoice needs the client’s address. Add it to the client.")
    return out


# ---------- What the page and the PDF both show ----------
async def view(db: Db, inv: dict[str, Any]) -> dict[str, Any]:
    draft, cur, note = inv["status"] == "draft", inv["currency"], inv["kind"] == "credit_note"
    empty, days = "[not filled in yet]", 30
    if draft:
        d = await details(db, inv["organisation_id"]) or {}
        s, b, days = {k: d.get(k) for k in SELLER}, await buyer(db, inv), d.get("payment_days", 30)
        registered, include, rate = bool(d.get("vat_registered")), bool(d.get("prices_include_vat")), d.get("vat_rate", 15)
        n = sums(inv["lines"], registered, include, rate)
    else:
        s, b, registered, include, rate, n = inv["seller"], inv["buyer"], inv["vat_registered"], inv["prices_include_vat"], inv["vat_rate"], inv
    async with db.system():
        original = await db.one("select number, issued_on from sales_invoices where id = %(i)s", i=inv["credits"]) if note else None
        credit = await db.all("select id, number, total_minor, reason, issued_on from sales_invoices where credits = %(i)s order by created_at", i=inv["id"])
        last = await db.val("select max(paid_on) from sales_payments where invoice_id = %(i)s", i=inv["id"]) if inv["status"] == "paid" else None
    # The large name is the one our team checked. The legal name stands under "From".
    status, legal = inv["status"], s["legal_name"] or f"Your business name {empty}"
    name = s["trading_name"] or legal
    left = n["total_minor"] - inv["credited_minor"] - inv["paid_minor"]
    after = [[k, cash(v, cur)] for k, v in (("Credited", inv["credited_minor"]), ("Paid so far", inv["paid_minor"])) if v]
    if after and status in ("issued", "paid") and left >= 0:
        after.append(["Left to pay", cash(left, cur)])
    bank = [[k, v] for k, v in (("Bank", s["bank_name"]), ("Account name", s["bank_account_name"]), ("Account number", s["bank_account_number"]), ("Branch code", s["bank_branch_code"]), ("SWIFT", s["bank_swift"])) if v]
    pay = [*bank, *([["Other ways to pay" if bank else "How", s["other_payment"]]] if s["other_payment"] else []), ["Reference", inv["number"] or "The invoice number"]]
    title = "Credit note" if note else "Tax invoice" if registered else "Invoice"
    return {
        "id": inv["id"], "kind": inv["kind"], "number": inv["number"], "status": state(inv), "title": title, "brand": {"name": name, "line": title},
        "stamp": "Draft" if draft else None if note else {"paid": "Paid", "credited": "Cancelled"}.get(status), "issued_on": inv["issued_on"], "due_on": inv["due_on"], "sent_at": inv["sent_at"],
        "facts": [[k, v] for k, v in (("Number", inv["number"] or "Given when it is sent"), ("Date", nice(inv["issued_on"]) or "The day it is sent"), ("Pay by", None if note else nice(inv["due_on"]) or f"{days} days later"), ("Paid on", nice(last)),
                                      ("For invoice", original and f"{original['number']}, {nice(original['issued_on'])}"), ("Your reference", inv["reference"])) if v],
        "seller": {"name": legal, "lines": [x for x in (f"Trading as {name}" if name.lower() != legal.lower() else None, f"Registration number {s['registration_number']}" if s["registration_number"] else None, f"VAT number {s['vat_number']}" if registered else None, s["address"] or f"Address {empty}", s["email"], s["phone"]) if x]},
        "buyer": {"name": b["name"], "lines": [x for x in (b["address"], f"Registration number {b['registration_number']}" if b["registration_number"] else None, f"VAT number {b['vat_number']}" if b["vat_number"] else None) if x]},
        "lines": [{"description": x["description"] + (f"\n{VAT_WORDS[x['vat']]}" if registered and x["vat"] in VAT_WORDS else ""), "quantity": x["quantity"], "unit": cash(x["unit_minor"], cur), "amount": cash(x["amount_minor"], cur)} for x in inv["lines"]],
        "amounts_note": ("Amounts include VAT" if include else "Amounts are without VAT") if registered and n["vat_minor"] else None,
        "totals": [["Total without VAT", cash(n["net_minor"], cur)], [f"VAT at {float(rate):g}%", cash(n["vat_minor"], cur)]] if registered else [], "total": ["Total credited" if note else "Total", cash(n["total_minor"], cur)], "after": after,
        "pay": pay if not note and status in ("draft", "issued") else None, "pay_note": f"Pay {name} directly and use the reference below. Afrivexis does not handle this payment.",
        "safe_note": f"Stay safe: if someone writes that the bank details have changed, do not pay. Call {name} first, on a number you already know.", "foot": "Made with Afrivexis",
        "notes": [x for x in (None if registered or draft and not s["legal_name"] else f"{name} is not registered for VAT, so no VAT is charged.", f"Reason: {inv['reason']}" if note else None, inv["note"], s["note"]) if x],
        "credit_notes": [{**c, "total": cash(c.pop("total_minor"), cur)} for c in credit], "credits": inv["credits"],
    }


def state(inv: dict[str, Any]) -> str:
    if inv["status"] != "issued" or inv["kind"] == "credit_note":
        return inv["status"]
    return "overdue" if inv["due_on"] and inv["due_on"] < today() else "part_paid" if inv["paid_minor"] else "issued"


async def pdf(db: Db, inv: dict[str, Any]) -> tuple[str, bytes]:
    from .invoice_pdf import draw
    return f"{'credit-note' if inv['kind'] == 'credit_note' else 'invoice'}-{inv['number'] or 'draft'}.pdf", await asyncio.to_thread(draw, await view(db, inv))


# ---------- Sending ----------
async def why_no_email(db: Db, inv: dict[str, Any], email: str | None) -> str | None:
    """Our address must not carry invoices from people we know nothing about, because fake invoices are a common fraud. The PDF is always free to download."""
    if not email:
        return "This client has no email address."
    async with db.system():
        if not await db.val("select 1 from organisations where id = %(o)s and verification_level > 0", o=inv["organisation_id"]):
            return "We can email invoices for you after our free company check. Until then, download the PDF and send it yourself."
        if await db.val("select count(*) from email_outbox e join sales_invoices i on i.id = e.sales_invoice_id where i.organisation_id = %(o)s and e.created_at > now() - interval '1 day'", o=inv["organisation_id"]) >= EMAILS_A_DAY:
            return f"You can send {EMAILS_A_DAY} emails to clients in one day. Try again tomorrow, or send the PDF yourself."
    return None


async def tell(db: Db, inv: dict[str, Any], key: str, *, email: bool) -> bool:
    """A client on Afrivexis sees it in its account. Anyone else gets an email with the PDF, in the merchant's name."""
    s, b, cur = inv["seller"], inv["buyer"], inv["currency"]
    left = cash(inv["total_minor"] - (0 if inv["kind"] == "credit_note" else inv["credited_minor"] + inv["paid_minor"]), cur)
    async with db.system():
        of = await db.val("select number from sales_invoices where id = %(i)s", i=inv["credits"]) if inv["credits"] else None
        if inv["client_org"]:
            text = {"client_invoice": f"{s['trading_name']} sent you invoice {inv['number']}", "client_reminder": f"{s['trading_name']} reminds you of invoice {inv['number']}", "client_paid": f"{s['trading_name']} received your payment for {inv['number']}", "client_credit_note": f"{s['trading_name']} sent you credit note {inv['number']}"}[key]
            await notify_org(db, inv["client_org"], "sales.read", "work", text, f"{left}, to be paid by {nice(inv['due_on'])}. You pay them directly." if key in ("client_invoice", "client_reminder") else "", f"/orgs/{inv['client_org']}/sales/received/{inv['id']}", email=not email)
        if email:
            # The address in the client list now, so a corrected address works for "Send again".
            to = await db.val("select email from sales_clients where id = %(c)s", c=inv["client_id"]) or b["email"]
            await mail.send_template(db, key, to, {"name": b["name"], "number": inv["number"], "seller": s["trading_name"], "total": left, "due": nice(inv["due_on"]), "invoice": of, "reason": inv["reason"]}, stream="client", sales_invoice_id=inv["id"], from_name=s["trading_name"], reply_to=s["email"])
        if email or inv["client_org"]:
            await db.run("update sales_invoices set sent_at = now(), sent_count = sent_count + 1 where id = %(i)s", i=inv["id"])
    return email or bool(inv["client_org"])


async def lock(db: Db, iid: UUID) -> dict[str, Any]:
    row = await db.one("select * from sales_invoices where id = %(i)s for update", i=iid)
    assert row
    return row


async def issue(db: Db, iid: UUID, by: UUID, *, email: bool) -> dict[str, Any]:
    async with db.system():
        inv = await lock(db, iid)
        if inv["status"] != "draft":
            raise conflict("not_a_draft", "This invoice was already sent.")
        d, to = await details(db, inv["organisation_id"]), await buyer(db, inv)
        if stop := blockers(inv, d, to):
            raise conflict("not_ready", " ".join(stop))
        assert d
        if email and (why := await why_no_email(db, inv, to["email"])):
            raise conflict("no_email", why)
        day = today()
        row = await db.update("sales_invoices", {"id": iid}, {
            **sums(inv["lines"], d["vat_registered"], d["prices_include_vat"], d["vat_rate"]), "vat_registered": d["vat_registered"], "prices_include_vat": d["prices_include_vat"], "vat_rate": d["vat_rate"], "seller": {k: d[k] for k in SELLER}, "buyer": to,
            "status": "issued", "issued_by": by, "issued_on": day, "due_on": day + timedelta(days=d["payment_days"]), "number": await db.val("select next_sales_number(%(o)s, 'invoice', %(p)s)", o=inv["organisation_id"], p=d["prefix"])})
        assert row
        await tell(db, row, "client_invoice", email=email)
        return row


async def settle(db: Db, iid: UUID) -> dict[str, Any]:
    """Counts the payments again and sets the status to match."""
    await db.run("""with p as (select coalesce(sum(amount_minor), 0) as n from sales_payments where invoice_id = %(i)s)
        update sales_invoices set paid_minor = p.n, status = case when credited_minor = total_minor then 'credited' when p.n + credited_minor >= total_minor then 'paid' else 'issued' end from p where id = %(i)s""", i=iid)
    return await lock(db, iid)


async def credit(db: Db, iid: UUID, amount: int | None, reason: str, by: UUID, *, email: bool) -> dict[str, Any]:
    async with db.system():
        inv = await lock(db, iid)
        if inv["kind"] != "invoice" or inv["status"] not in ("issued", "paid"):
            raise conflict("not_open", "Only a sent invoice can get a credit note.")
        left = inv["total_minor"] - inv["credited_minor"]
        amount = amount or left
        if amount > left:
            raise conflict("too_much", f"At most {cash(left, inv['currency'])} can still be credited.")
        if email and (why := await why_no_email(db, inv, inv["buyer"]["email"])):
            raise conflict("no_email", why)
        used = int(await db.val("select coalesce(sum(vat_minor), 0) from sales_invoices where credits = %(i)s", i=iid))
        vat = inv["vat_minor"] - used if amount == left else min(share(amount, inv["vat_minor"], inv["total_minor"]), inv["vat_minor"] - used)
        prefix = inv["number"].rsplit("-", 1)[0]
        row = await db.insert("sales_invoices", "*", organisation_id=inv["organisation_id"], kind="credit_note", status="issued", credits=iid, reason=reason, client_id=inv["client_id"], client_org=inv["client_org"], project_id=inv["project_id"], currency=inv["currency"], reference=inv["reference"],
                              lines=lines_json([line(f"Credit for invoice {inv['number']}", Decimal(1), amount, "standard")]), vat_registered=inv["vat_registered"], prices_include_vat=True, vat_rate=inv["vat_rate"], net_minor=amount - vat, vat_minor=vat, total_minor=amount,
                              seller=inv["seller"], buyer=inv["buyer"], number=await db.val("select next_sales_number(%(o)s, 'credit_note', %(p)s)", o=inv["organisation_id"], p=prefix), issued_on=today(), created_by=by, issued_by=by)
        await db.run("update sales_invoices set credited_minor = credited_minor + %(a)s where id = %(i)s", a=amount, i=iid)
        await settle(db, iid)
        await tell(db, row, "client_credit_note", email=email)
        return row

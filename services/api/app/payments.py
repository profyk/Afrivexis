"""Paying Afrivexis online: plans, invoices, renewals from a saved card, and money back.

Three rules keep the money right. We write down what we are about to ask before we ask it. We believe only what Paystack
answers when we ask it ourselves, never the message or the browser that told us to look. And whatever arrives is recorded,
even when something else is wrong; then a person gets it to look at."""
from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4

from . import invoices, mail, paystack
from .batch import Faults, each
from .config import settings
from .context import write_audit
from .db import Db, transaction
from .errors import ApiError, conflict, invalid, not_found
from .notify import notify, notify_org

log = logging.getLogger("afrivexis.payments")
COOLING_OFF = timedelta(days=7)
KEEP_OPEN = timedelta(days=1)  # how long someone may take on the payment page
TRY_AGAIN = (1, 2, 3)  # days between attempts on a saved card: four attempts in about a week
LATE_DAYS = 7  # after the last day to pay, the plan goes on for this long
CHANNELS = {"card": "Card", "eft": "Bank payment", "bank": "Bank payment", "capitec_pay": "Capitec Pay", "apple_pay": "Apple Pay"}
UNAVAILABLE = ApiError(503, "payment_unavailable", "The payment page does not open right now. Nothing was taken. Please try again in a few minutes.")
LIVE_HOLDER = """(s.user_id is null or exists (select 1 from users u where u.id = s.user_id and u.status = 'active' and not exists (select 1 from data_requests d where d.user_id = u.id and d.kind = 'deletion' and d.status = 'scheduled')))
    and (s.organisation_id is null or exists (select 1 from organisations o where o.id = s.organisation_id and o.status = 'active'))"""


def path(row: dict[str, Any], page: str = "plan") -> str:
    return f"/orgs/{row['organisation_id']}/{page}" if row["organisation_id"] else f"/account/{page}"


def can_sell(p: dict[str, Any]) -> bool:
    """Only a plan with a fixed, decided price in rand can be bought without talking to us."""
    return bool(p["price_minor"]) and p["currency"].strip() == "ZAR" and not p["price_from"] and not p["indicative"] and p["billing_interval"] != "custom"


async def free_months(db: Db) -> int:
    return int(await db.val("select value ->> 'yearly_months_free' from system_settings where key = 'pricing'") or 0)


async def selling(db: Db) -> bool:
    return settings().payments_ready and bool(await db.val("select enabled from feature_flags where key = 'billing'"))


async def active(db: Db, org: UUID | None, user: UUID | None, lock: bool = False) -> dict[str, Any] | None:
    return await db.one(f"select * from subscriptions where status = 'active' and (ends_at is null or ends_at > now()) and (organisation_id = %(o)s or user_id = %(u)s){' for update' if lock else ''}", o=org, u=user)  # noqa: S608


async def quote(db: Db, plan: str, interval: str, org: UUID | None, user: UUID | None) -> dict[str, Any]:
    """What this plan costs this member today, with VAT. Call inside `db.system()`."""
    p = await db.one("select * from subscription_plans where code = %(c)s", c=plan)
    abroad = await db.val("select international from organisations where id = %(o)s", o=org)
    if not p or p["audience"] != ("international" if abroad else "organisation" if org else "person"):
        raise not_found("This plan")
    if not can_sell(p) or (p["billing_interval"] == "year" and interval == "month"):
        raise conflict("by_agreement", "This plan can’t be bought online. Ask us and we will help you.")
    line, first, end = invoices.plan_line({"plan": p["name"], "starts_at": datetime.now(UTC), "billing_interval": interval, "plan_interval": p["billing_interval"], "locked_price_minor": None, "price_minor": p["price_minor"]}, await free_months(db), invoices.today())
    details, vat = await invoices.rules(db)
    draft = {"lines": [line], "currency": "ZAR", "vat_mode": "standard", "organisation_id": org, "user_id": user}
    to = await invoices.buyer(db, draft)
    if invoices.missing(details, vat) or (vat in ("included", "excluded") and (to["country_code"] or "ZA") != "ZA"):
        raise conflict("by_agreement", "We can’t sell you this plan online yet. Ask us and we will help you.")
    if invoices.blockers(draft, details, vat, to):  # what is left is the address that a large tax invoice needs
        raise conflict("address_needed", "The invoice for this plan needs your address. Add it under Invoices, then choose the plan again.")
    return {**invoices.amounts([line], vat, details["vat_rate"], "standard"), "line": line, "period_start": first, "period_end": end, "price_minor": p["price_minor"], "name": p["name"]}


# ---------- Starting a payment ----------
async def _open(db: Db, payer: dict[str, Any], keep_card: bool, cancel: str, same: str, **row: Any) -> str:
    """The address of the payment page. Pressing the button twice opens the same payment, so nobody pays twice."""
    who = {"organisation_id": row["organisation_id"], "user_id": row["user_id"]}

    async def open_page() -> str | None:
        return await db.val(f"select checkout_url from payments where status = 'started' and origin = 'member' and checkout_url is not null and created_at > now() - interval '30 minutes' and amount_minor = %(amount_minor)s and keep_card = %(k)s and {same} order by created_at desc limit 1", k=keep_card, **row)  # noqa: S608 - `same` is one of two fixed texts

    async with db.system():
        if old := await open_page():
            return old
    ref = f"afx-{uuid4().hex}"
    back = path(who, "plan/done")
    try:
        async with db.away():
            url = await paystack.start(ref, row["amount_minor"], "ZAR", payer["email"], f"{settings().web_url}{back}", f"{settings().web_url}{cancel}", keep_card)
    except (paystack.Refused, paystack.Unsure) as e:
        log.warning("payment page refused: %s", e)
        raise UNAVAILABLE from e
    async with db.system():
        await db.run("select pg_advisory_xact_lock(hashtext(%(w)s))", w=f"pay:{row['organisation_id'] or row['user_id']}")
        if old := await open_page():  # the second press of two at the same moment. Its own new page is never shown, so it can't be paid.
            return old
        await db.insert("payments", reference=ref, test=settings().payments_test, started_by=payer["id"], keep_card=keep_card, checkout_url=url, **row)
    return url


async def buy(db: Db, payer: dict[str, Any], org: UUID | None, plan: str, interval: str, renew: bool, seen: int) -> str:
    user = None if org else payer["id"]
    async with db.system():
        if not await selling(db):
            raise conflict("not_on_sale", "Paid plans are not on sale yet.")
        if (now := await active(db, org, user)) and now["origin"] == "payment":
            if now["ends_at"]:
                raise conflict("still_running", f"Your plan runs until {invoices.nice(last_day(now))}. You can keep it, or choose a plan again after that day.")
            raise conflict("has_plan", "You already have a paid plan. To change it, stop the renewal first and choose again when it ends.")
        q = await quote(db, plan, interval, org, user)
        if q["total_minor"] != seen:
            raise conflict("price_changed", "The price changed while this page was open. Load it again to see the new price.")
    return await _open(db, payer, renew, path({"organisation_id": org}, "plan"), "purpose = 'plan' and plan_code = %(plan_code)s and billing_interval = %(billing_interval)s and (organisation_id = %(organisation_id)s or user_id = %(user_id)s)",
                       purpose="plan", organisation_id=org, user_id=user, plan_code=plan, billing_interval=interval, price_minor=q["price_minor"], line=q["line"], period_start=q["period_start"], period_end=q["period_end"], amount_minor=q["total_minor"])


def payable(inv: dict[str, Any]) -> bool:
    return settings().payments_ready and inv["kind"] == "invoice" and inv["status"] == "issued" and inv["currency"].strip() == "ZAR" and inv["total_minor"] > inv["credited_minor"]


async def pay_invoice(db: Db, payer: dict[str, Any], iid: UUID, keep_card: bool) -> str:
    async with db.system():
        inv = await invoices.lock(db, iid)
        assert inv
        if not payable(inv):
            raise conflict("not_open", "This invoice can’t be paid online. It may be paid already.")
        if await db.val("select 1 from payments where invoice_id = %(i)s and status = 'started' and origin = 'renewal'", i=iid):
            raise conflict("being_paid", "We are taking this payment from your card right now. Look again in a few minutes.")
        keep_card = keep_card and bool(await db.val("select 1 from subscriptions where id = %(s)s and status = 'active'", s=inv["subscription_id"]))
    return await _open(db, payer, keep_card, f"{path(inv, 'invoices')}/{iid}", "invoice_id = %(invoice_id)s",
                       purpose="invoice", organisation_id=inv["organisation_id"], user_id=inv["user_id"], invoice_id=iid, subscription_id=inv["subscription_id"], amount_minor=inv["total_minor"] - inv["credited_minor"])


# ---------- What came of it ----------
async def look(reference: str) -> dict[str, Any] | None:
    """Asks Paystack and writes down the answer. Safe to repeat as often as we like."""
    tx = await paystack.verify(reference)
    async with transaction() as db:
        return await settle(db, reference, tx)


async def settle(db: Db, reference: str, tx: dict[str, Any] | None) -> dict[str, Any] | None:
    async with db.system():
        p = await db.one("select * from payments where reference = %(r)s for update", r=reference)
        if not p or p["status"] == "paid":
            return p
        said = str((tx or {}).get("status", ""))
        if tx and said == "success":
            return await _arrived(db, p, tx)
        old = p["created_at"] < datetime.now(UTC) - KEEP_OPEN
        # On the payment page someone can try another card after a refusal, so there "failed" is not the end until the day is over.
        if tx is None and (p["origin"] == "renewal" or old):
            status, why = "failed", "It did not reach the bank"
        elif said in ("failed", "reversed") or (old and p["origin"] == "renewal" and said not in ("pending", "processing", "queued")):
            status, why = "failed", str((tx or {}).get("gateway_response") or "The bank said no")[:200]
        elif (old and said in ("abandoned", "")) or p["created_at"] < datetime.now(UTC) - 7 * KEEP_OPEN:
            status, why = "abandoned", None
        else:
            return p
        if p["status"] == status:
            return p
        row = await db.update("payments", {"id": p["id"]}, {"status": status, "failure": why})
        assert row
        if status == "failed" and p["origin"] == "renewal":
            await _card_said_no(db, row)
        return row


async def _arrived(db: Db, p: dict[str, Any], tx: dict[str, Any]) -> dict[str, Any]:
    got, problem = int(tx.get("amount") or 0), None
    if got != p["amount_minor"] or str(tx.get("currency")) != "ZAR" or str(tx.get("reference")) != p["reference"] or (tx.get("domain") == "test") != p["test"]:
        problem = "Paystack reports another amount, currency or kind of payment than we asked for. Compare it there first."
    row = await db.update("payments", {"id": p["id"]}, {"status": "paid", "failure": None, "received_minor": got, "fee_minor": int(tx.get("fees") or 0), "channel": str(tx.get("channel") or "")[:40], "provider_id": str(tx.get("id") or ""), "paid_at": _moment(tx.get("paid_at")), "problem": problem})
    assert row
    if not problem:
        problem = await (_settle_invoice if p["purpose"] == "invoice" else _settle_plan)(db, row, tx)
    row = await db.update("payments", {"id": p["id"]}, {"problem": problem, "settled": not problem or problem.startswith("The plan")})
    assert row
    await write_audit(db, None, p["organisation_id"], "payment.arrived", target=("payment", p["id"]), changes={"amount_minor": got, "purpose": p["purpose"], "problem": problem})
    if problem:
        await tell_finance(db, "A payment needs you", problem, f"/admin/payments/{p['id']}")
    return row


def _moment(x: Any) -> datetime:
    try:
        t = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=UTC)
    except ValueError:
        return datetime.now(UTC)


async def _settle_invoice(db: Db, p: dict[str, Any], tx: dict[str, Any]) -> str | None:
    inv = await invoices.lock(db, p["invoice_id"]) if p["invoice_id"] else None
    if not inv or inv["status"] != "issued" or inv["total_minor"] - inv["credited_minor"] != p["received_minor"]:
        return "The invoice was already paid, changed or cancelled when this money came. Give it back."
    await mark(db, inv["id"], p)
    if p["keep_card"] and inv["subscription_id"]:
        await _keep_card(db, p, tx, inv["subscription_id"])
    return None


async def mark(db: Db, invoice: UUID, p: dict[str, Any]) -> dict[str, Any]:
    return await invoices.mark_paid(db, invoice, p["paid_at"].astimezone(invoices.HOME).date(), "card" if p["channel"] == "card" else "online", p["reference"], None)


async def _settle_plan(db: Db, p: dict[str, Any], tx: dict[str, Any]) -> str | None:
    """Gives the plan, then makes the invoice for it, already marked as paid."""
    old = await active(db, p["organisation_id"], p["user_id"], lock=True)
    if old and old["origin"] == "payment":
        return "This member already had a paid plan when this money came. Give it back."
    holder = await db.val("select status from organisations where id = %(o)s union all select status from users where id = %(u)s", o=p["organisation_id"], u=p["user_id"])
    if holder in ("closed", "closing", "deleted"):
        return "The account was closed when this money came. Give it back."
    await db.run("update subscriptions set status = 'ended', ends_at = least(coalesce(ends_at, now()), now()) where status = 'active' and (organisation_id = %(o)s or user_id = %(u)s)", o=p["organisation_id"], u=p["user_id"])
    sub = await db.insert("subscriptions", "*", organisation_id=p["organisation_id"], user_id=p["user_id"], plan_code=p["plan_code"], origin="payment", billing_interval=p["billing_interval"], starts_at=p["paid_at"])
    # Whoever pays keeps the price they agreed to. The first members also keep it as a promise, with their number.
    await db.run("update subscriptions set locked_price_minor = %(m)s, locked_currency = 'ZAR' where id = %(s)s", m=p["price_minor"], s=sub["id"])
    line, first, end = invoices.plan_line({**sub, "plan": "", "plan_interval": "month", "price_minor": 0}, 0, p["paid_at"].astimezone(invoices.HOME).date())
    inv = await db.insert("invoices", "*", source="automatic", subscription_id=sub["id"], user_id=p["user_id"], organisation_id=p["organisation_id"], currency="ZAR", lines=invoices.lines_json([p["line"]]), period_start=first, period_end=end)
    await db.run("update payments set subscription_id = %(s)s, invoice_id = %(i)s where id = %(p)s", s=sub["id"], i=inv["id"], p=p["id"])
    if p["keep_card"]:
        await _keep_card(db, p, tx, sub["id"])
    details, vat = await invoices.rules(db)
    if stop := invoices.blockers(inv, details, vat, await invoices.buyer(db, inv)):
        await db.run("update invoices set hold = %(h)s where id = %(i)s", h="Already paid online. " + " ".join(stop), i=inv["id"])
        return "The plan is active, but its invoice waits for a person."
    await invoices.issue(db, inv["id"], None)  # finds this payment and marks itself as paid
    if await db.val("select status from invoices where id = %(i)s", i=inv["id"]) != "paid":
        return "The plan is active, but the VAT rule changed during the payment, so the invoice has another total. Correct it with a credit note."
    return None


async def _keep_card(db: Db, p: dict[str, Any], tx: dict[str, Any], sub: UUID) -> None:
    a = tx.get("authorization") or {}
    if not a.get("reusable") or a.get("channel") != "card" or not a.get("authorization_code"):
        await db.run("update subscriptions set auto_renew = false where id = %(s)s and card_id is null", s=sub)
        return
    old = await db.one("select * from payment_cards where removed_at is null and (organisation_id = %(o)s or user_id = %(u)s) for update", o=p["organisation_id"], u=p["user_id"])
    last4, month, year = str(a.get("last4") or ""), str(a.get("exp_month") or ""), str(a.get("exp_year") or "")
    values = {"token": a["authorization_code"], "email": (tx.get("customer") or {}).get("email") or "", "signature": a.get("signature"), "brand": str(a.get("brand") or a.get("card_type") or "Card").strip()[:30], "last4": last4 if len(last4) == 4 and last4.isdecimal() else None,
              "exp_month": int(month) if month.isdecimal() and 1 <= int(month) <= 12 else None, "exp_year": int(year) if year.isdecimal() and 2000 <= int(year) <= 2100 else None, "bank": a.get("bank"), "added_by": p["started_by"]}
    if old and old["signature"] and old["signature"] == values["signature"]:
        await db.update("payment_cards", {"id": old["id"]}, values, "id")
        card = old["id"]
    else:
        if old:
            await db.run("update payment_cards set removed_at = now() where id = %(i)s", i=old["id"])
        card = (await db.insert("payment_cards", organisation_id=p["organisation_id"], user_id=p["user_id"], **values))["id"]
    await db.run("update subscriptions set auto_renew = true, card_id = %(c)s where id = %(s)s and status = 'active' and ends_at is null", c=card, s=sub)


async def _card_said_no(db: Db, p: dict[str, Any]) -> None:
    inv = await db.one("select * from invoices where id = %(i)s", i=p["invoice_id"])
    if inv and inv["status"] == "issued":
        await invoices.tell(db, inv, "payment_failed", f"We could not take the payment for {inv['number']}", {"total": invoices.cash(p["amount_minor"], "ZAR"), "until": invoices.nice(last_chance(inv))})


async def tell_finance(db: Db, title: str, body: str, link: str) -> None:
    async with db.system():
        people = await db.all("select distinct s.user_id from staff_roles s join role_permissions r on r.role_code = s.role_code and r.permission_code = 'invoices.manage' where s.ended_at is null")
    for x in people:
        await notify(db, x["user_id"], "account", title, body, link)


# ---------- Stopping and going on ----------
def last_chance(inv: dict[str, Any]) -> date:
    return inv["due_on"] + timedelta(days=LATE_DAYS)


def last_day(sub: dict[str, Any]) -> date:
    return (sub["ends_at"] - timedelta(seconds=1)).astimezone(invoices.HOME).date()


def refundable(sub: dict[str, Any]) -> bool:
    return sub["origin"] == "payment" and sub["starts_at"] > datetime.now(UTC) - COOLING_OFF


async def next_day(db: Db, s: dict[str, Any]) -> date:
    _, _, end = invoices.plan_line({**s, "plan": "", "plan_interval": "month", "price_minor": 0}, 0, invoices.today())
    return end + timedelta(days=1)


async def end_now(db: Db, sub: UUID, reason: str) -> None:
    """Ends a plan and cancels its invoices that nobody paid, so no debt stays behind."""
    await db.run("update subscriptions set status = 'ended', ends_at = now(), auto_renew = false where id = %(s)s and status = 'active'", s=sub)
    for i in await db.all("select id from invoices where subscription_id = %(s)s and kind = 'invoice' and status = 'issued' and source = 'automatic' and not exists (select 1 from payments p where p.invoice_id = invoices.id and p.status = 'paid')", s=sub):
        await invoices.credit(db, i["id"], None, reason, None)
    await db.run("delete from invoices i where subscription_id = %(s)s and status = 'draft' and source = 'automatic' and not exists (select 1 from payments p where p.invoice_id = i.id)", s=sub)


async def cancel(db: Db, org: UUID | None, user: UUID | None, money_back: bool, by: UUID) -> dict[str, Any]:
    async with db.system():
        s = await active(db, org, user, lock=True)
        if not s or s["origin"] != "payment":
            raise conflict("no_plan", "There is no paid plan to stop.")
        if money_back:
            if not refundable(s):
                raise conflict("too_late", "Money back is possible for seven days after you bought the plan. You can still stop the renewal.")
            p = await db.one("select * from payments where subscription_id = %(s)s and purpose = 'plan' and status = 'paid' for update", s=s["id"])
            await end_now(db, s["id"], "The member took the purchase back within seven days.")
            left = await unreturned(db, p) if p else 0
            if p and left:
                await give_back(db, p["id"], left, "You took the purchase back within seven days.", by, "cooling_off")
            return {"ended": True, "refund_minor": left}
        if await db.val("select 1 from invoices where subscription_id = %(s)s and kind = 'invoice' and status = 'issued' and source = 'automatic'", s=s["id"]):
            if await db.val("select 1 from payments p join invoices i on i.id = p.invoice_id where i.subscription_id = %(s)s and p.status = 'started' and p.origin = 'renewal'", s=s["id"]):
                raise conflict("being_paid", "We are taking a payment from your card right now. Try again in a few minutes.")
            await end_now(db, s["id"], "The member stopped the plan before paying for this period.")
            return {"ended": True, "refund_minor": 0}
        if not s["ends_at"]:
            ends = datetime.combine(await next_day(db, s), time(), invoices.HOME)
            await db.run("update subscriptions set ends_at = %(e)s, cancelled_at = now() where id = %(s)s", e=ends, s=s["id"])
        return {"ended": False, "refund_minor": 0}


async def resume(db: Db, org: UUID | None, user: UUID | None) -> None:
    async with db.system():
        if not await db.run("update subscriptions set ends_at = null, cancelled_at = null where status = 'active' and origin = 'payment' and cancelled_at is not null and ends_at > now() and (organisation_id = %(o)s or user_id = %(u)s)", o=org, u=user):
            raise conflict("not_stopped", "This plan can’t be continued. Choose a plan again.")


async def drop_card(db: Db, org: UUID | None, user: UUID | None) -> None:
    async with db.system():
        await db.run("update subscriptions set auto_renew = false, card_id = null where status = 'active' and (organisation_id = %(o)s or user_id = %(u)s)", o=org, u=user)
        await db.run("update payment_cards set removed_at = now() where removed_at is null and (organisation_id = %(o)s or user_id = %(u)s)", o=org, u=user)


async def leave(db: Db, org: UUID | None, user: UUID | None) -> None:
    """An account that closes: nothing is charged again and the card is forgotten."""
    for s in await db.all("select id from subscriptions where status = 'active' and (organisation_id = %(o)s or user_id = %(u)s)", o=org, u=user):
        await end_now(db, s["id"], "The account was closed.")
    await drop_card(db, org, user)


async def state(db: Db, org: UUID | None, user: UUID | None) -> dict[str, Any]:
    """Everything the plan page shows about paying."""
    async with db.system():
        s, sells = await active(db, org, user), await selling(db)
        out: dict[str, Any] = {"selling": sells, "test": settings().payments_test and settings().payments_ready, "choices": [], "paid": None, "card": None, "open_invoice": None}
        out["card"] = await db.one("select brand, last4, exp_month, exp_year from payment_cards where removed_at is null and (organisation_id = %(o)s or user_id = %(u)s)", o=org, u=user)
        if s and s["origin"] == "payment":
            inv = await db.one("select id, number, total_minor - credited_minor as left_minor, due_on from invoices where subscription_id = %(s)s and kind = 'invoice' and status = 'issued' order by issued_on limit 1", s=s["id"])
            nxt = await next_day(db, s)
            out["open_invoice"] = inv and {**inv, "until": last_chance(inv), "online": settings().payments_ready}
            out["paid"] = {"interval": s["billing_interval"], "auto_renew": s["auto_renew"] and bool(s["card_id"]), "next_on": None if s["ends_at"] else nxt, "last_day": last_day(s) if s["ends_at"] else None, "money_back_until": s["starts_at"] + COOLING_OFF if refundable(s) else None,
                           "next_minor": await renewal_total(db, s, nxt), "founding_number": s["founding_number"]}
        elif sells:
            abroad = await db.val("select international from organisations where id = %(o)s", o=org)
            for p in await db.all("select * from subscription_plans where audience = %(a)s order by sort", a="international" if abroad else "organisation" if org else "person"):
                if not can_sell(p):
                    continue
                prices, why = {}, None
                for i in ("month", "year"):
                    try:
                        q = await quote(db, p["code"], i, org, user)
                        prices[i] = {k: q[k] for k in ("net_minor", "vat_minor", "total_minor")}
                    except ApiError as e:
                        why = {"code": e.code, "message": e.message}
                out["choices"].append({"code": p["code"], "name": p["name"], "description": p["description"], "prices": prices, "problem": why if not prices else None})
        return out


async def renewal_total(db: Db, s: dict[str, Any], on: date) -> int:
    full = await db.one(invoices.PLANS + " where s.id = %(i)s", i=s["id"])
    assert full
    line, _, _ = invoices.plan_line(full, await free_months(db), on)
    details, vat = await invoices.rules(db)
    return invoices.amounts([line], vat, details["vat_rate"], "standard")["total_minor"]


# ---------- Money back ----------
async def unreturned(db: Db, p: dict[str, Any]) -> int:
    return int((p["received_minor"] or 0) - await db.val("select coalesce(sum(amount_minor), 0) from refunds where payment_id = %(p)s and status <> 'failed'", p=p["id"]))


async def give_back(db: Db, payment: UUID, amount: int | None, reason: str, by: UUID, kind: str = "staff", end_plan: bool = False) -> dict[str, Any]:
    """Makes the credit note and puts the refund in the queue. The worker sends it, so a broken connection can't lose it or send it twice.
    `outside` means that the money already went back through Paystack itself, so only our books follow."""
    async with db.system():
        p = await db.one("select * from payments where id = %(p)s for update", p=payment)
        if not p or p["status"] != "paid":
            raise conflict("not_paid", "No money arrived for this payment.")
        left = await unreturned(db, p)
        amount = amount or left
        if not left or amount > left:
            raise invalid("amount_minor", f"At most {invoices.cash(left, 'ZAR')} can still go back.")
        inv = await invoices.lock(db, p["invoice_id"]) if p["settled"] and p["invoice_id"] else None
        if inv and inv["status"] == "draft":  # it was never sent, so there is nothing to correct
            if amount < left:
                raise conflict("invoice_first", "Send the waiting invoice first. The refund then gets its credit note.")
            await db.run("delete from invoices where id = %(i)s", i=inv["id"])
            inv = None
        note = await invoices.credit(db, inv["id"], amount, reason, by) if inv and inv["status"] != "credited" else None
        row = await db.insert("refunds", "*", payment_id=p["id"], credit_note_id=note and note["id"], reference=f"afx-r-{uuid4().hex}", amount_minor=amount, reason=reason, kind=kind, asked_by=by, status="processed" if kind == "outside" else "queued")
        if amount == left:
            await db.run("update payments set problem = null where id = %(p)s", p=p["id"])
        if end_plan and p["subscription_id"]:
            await end_now(db, p["subscription_id"], "The plan was refunded.")
        return row


async def again(db: Db, payment: UUID, refund: UUID, by: UUID) -> bool:
    async with db.system():
        r = await db.one("select r.* from refunds r join payments p on p.id = r.payment_id where r.id = %(r)s and p.id = %(p)s and r.status = 'failed' and not exists (select 1 from refunds n where n.payment_id = p.id and n.created_at > r.created_at) for update of p", r=refund, p=payment)
        if r:
            await db.insert("refunds", payment_id=payment, credit_note_id=r["credit_note_id"], reference=f"afx-r-{uuid4().hex}", amount_minor=r["amount_minor"], reason=r["reason"], kind=r["kind"], asked_by=by)
        return bool(r)


async def _refund_result(db: Db, r: dict[str, Any], found: dict[str, Any]) -> None:
    said = str(found.get("status") or "pending").replace("-", "_")
    status = {"processed": "processed", "failed": "failed", "needs_attention": "needs_attention"}.get(said, "pending")
    async with db.system():
        now = await db.one("select * from refunds where id = %(i)s for update", i=r["id"])
        if not now or now["status"] in ("processed", "failed"):
            return
        await db.run("update refunds set status = %(s)s, checked_at = now(), failure = %(f)s where id = %(i)s", s=status, f="The bank could not pay it out" if status == "failed" else None, i=r["id"])
        p = await db.one("select * from payments where id = %(p)s", p=r["payment_id"])
        assert p
        if now["status"] == "queued" and status in ("pending", "processed"):
            await _money_back_mail(db, p, r)
        if status in ("failed", "needs_attention") and now["status"] != status:
            await tell_finance(db, "A refund did not go through", f"{invoices.cash(r['amount_minor'], 'ZAR')} for payment {p['reference']}.", f"/admin/payments/{p['id']}")


async def _money_back_mail(db: Db, p: dict[str, Any], r: dict[str, Any]) -> None:
    total, link = invoices.cash(r["amount_minor"], "ZAR"), path(p)
    if p["organisation_id"]:
        await notify_org(db, p["organisation_id"], "billing.read", "account", f"We sent {total} back to you", "", link, email=False)
    else:
        await notify(db, p["user_id"], "account", f"We sent {total} back to you", "", link, email=False)
    u = await db.one("select id, email, display_name from users where id = %(u)s and email is not null", u=p["started_by"])
    if u:
        await mail.send_template(db, "refund_sent", u["email"], {"name": u["display_name"], "total": total, "reason": r["reason"]}, link=link, user_id=u["id"], stream="billing")


async def send_refunds() -> int:
    """Sends what is in the queue, and asks about what is on its way."""
    async with transaction() as db:
        due = await db.all("select r.*, p.reference as payment from refunds r join payments p on p.id = r.payment_id where r.status = 'queued' or (r.status in ('pending','needs_attention') and coalesce(r.checked_at, r.created_at) < now() - interval '6 hours') order by r.created_at limit 50")
    for r in due:
        try:
            found = await paystack.refund(r["reference"], r["payment"], r["amount_minor"]) if r["status"] == "queued" else await paystack.find_refund(r["reference"])
        except paystack.Unsure as e:
            log.warning("refund %s: %s", r["reference"], e)
            continue
        except paystack.Refused as e:
            if e.status in (401, 403):
                log.error("refund %s: %s", r["reference"], e)
                continue
            async with transaction() as db:
                await db.run("update refunds set status = 'failed', failure = %(f)s where id = %(i)s and status = 'queued'", f=str(e), i=r["id"])
                await tell_finance(db, "Paystack refused a refund", str(e), f"/admin/payments/{r['payment_id']}")
            continue
        async with transaction() as db:
            await _refund_result(db, r, found or {})
    return len(due)


async def look_refunds(payment: str, reference: str | None) -> None:
    """A message says something happened to a refund of this payment."""
    async with transaction() as db:
        p = await db.one("select * from payments where reference = %(r)s", r=payment)
        ours = await db.all("select * from refunds where payment_id = %(p)s", p=p["id"]) if p else []
        if p and reference and not ours and not p["problem"]:
            text = "Money for this payment was given back in Paystack itself. Record it here, so the invoice is corrected too."
            await db.run("update payments set problem = %(t)s where id = %(p)s", t=text, p=p["id"])
            await tell_finance(db, "A payment needs you", text, f"/admin/payments/{p['id']}")
    for r in ours:
        if r["status"] in ("pending", "needs_attention") and (found := await paystack.find_refund(r["reference"])):
            async with transaction() as db:
                await _refund_result(db, r, found)


async def disputed(event: str, data: dict[str, Any]) -> None:
    """A member asked the bank for the money back. Paystack gives us a few days to answer, on its own site."""
    ref = (data.get("transaction") or {}).get("reference")
    async with transaction() as db:
        p = await db.one("select * from payments where reference = %(r)s for update", r=ref)
        if not p:
            return
        if event != "charge.dispute.resolve":
            due = _moment(data["dueAt"]) if data.get("dueAt") else None
            await db.run("update payments set dispute = 'open', dispute_due = coalesce(%(d)s, dispute_due) where id = %(p)s", d=due, p=p["id"])
            await tell_finance(db, "A member disputes a payment", f"Answer in Paystack{f' before {invoices.nice(due.astimezone(invoices.HOME).date())}' if due else ' within a few days'}, or the money goes back by itself.", f"/admin/payments/{p['id']}")
        else:
            lost = str(data.get("resolution")) in ("merchant-accepted", "auto-accepted")
            text = "The bank gave this money back to the member after a dispute. Record it here, so the invoice is corrected too."
            await db.run("update payments set dispute = %(d)s, problem = case when %(l)s then %(t)s else problem end where id = %(p)s", d="lost" if lost else "won", l=lost, t=text, p=p["id"])


# ---------- The worker ----------
async def collect() -> int:
    """Takes renewals from saved cards. The payment is written down and saved before the bank is asked, so a crash can't charge twice."""
    if not settings().payments_ready:
        return 0
    async with transaction() as db:
        if not await selling(db):
            return 0
        due = await db.all(f"""select i.id, i.total_minor - i.credited_minor as amount, coalesce(n.tries, 0) as tries, n.last from invoices i join subscriptions s on s.id = i.subscription_id
            left join lateral (select count(*) as tries, max(created_at) as last from payments p where p.invoice_id = i.id and p.origin = 'renewal') n on true
            where i.kind = 'invoice' and i.status = 'issued' and i.source = 'automatic' and i.currency = 'ZAR' and s.status = 'active' and s.origin = 'payment' and s.auto_renew and s.card_id is not null and (s.ends_at is null or s.ends_at > now()) and {LIVE_HOLDER}
              and not exists (select 1 from payments p where p.invoice_id = i.id and (p.status = 'paid' or (p.status = 'started' and (p.origin = 'renewal' or p.created_at > now() - interval '1 hour')))) order by i.issued_on limit 500""")  # noqa: S608
    n = 0
    for d in due:
        if d["tries"] > len(TRY_AGAIN) or (d["tries"] and datetime.now(UTC) - d["last"] < timedelta(days=TRY_AGAIN[d["tries"] - 1])):
            continue
        async with transaction() as db:
            inv = await invoices.lock(db, d["id"])
            card = await db.one("select c.* from payment_cards c join subscriptions s on s.card_id = c.id where s.id = %(s)s and s.auto_renew and s.status = 'active' and c.removed_at is null", s=inv and inv["subscription_id"])
            before = await db.val("select max(received_minor) from payments where subscription_id = %(s)s and status = 'paid'", s=inv and inv["subscription_id"])
            if not inv or inv["status"] != "issued" or not card:
                continue
            amount, ref = inv["total_minor"] - inv["credited_minor"], f"afx-{uuid4().hex}"
            if amount <= 0 or amount > (before or 0):  # never more than the member agreed to before; they get the invoice and decide
                continue
            await db.insert("payments", reference=ref, test=settings().payments_test, purpose="invoice", origin="renewal", organisation_id=inv["organisation_id"], user_id=inv["user_id"], invoice_id=inv["id"], subscription_id=inv["subscription_id"], amount_minor=amount)
        try:
            await paystack.charge(ref, amount, "ZAR", card["email"], card["token"])
        except (paystack.Refused, paystack.Unsure) as e:
            log.warning("renewal %s: %s", ref, e)
        n += 1
        try:
            await look(ref)
        except paystack.Unsure as e:
            log.warning("renewal %s: %s", ref, e)  # `follow` asks again
    return n


async def follow() -> int:
    """Asks what came of payments that are still open: someone closed the page too early, or a message got lost."""
    async with transaction() as db:
        open_ = await db.all("select reference from payments where status = 'started' and created_at < now() - case origin when 'renewal' then interval '2 minutes' else interval '10 minutes' end and (updated_at = created_at or updated_at < now() - least(interval '1 hour', (now() - created_at) / 4)) order by updated_at limit 100")
    n = 0
    for p in open_:
        try:
            r = await look(p["reference"])
        except paystack.Unsure as e:
            log.warning("payment %s: %s", p["reference"], e)
            continue
        if r and r["status"] != "started":
            n += 1
        else:
            async with transaction() as db:
                await db.run("update payments set updated_at = now() where reference = %(r)s", r=p["reference"])
    return n


async def late() -> int:
    """Reminds members of a plan that is not paid, ends it when the time is over, and tells yearly members before a renewal."""
    async with transaction() as db:
        if not await selling(db):
            return 0
        unpaid = await db.all(f"""select i.*, s.id as sub, s.plan_code, exists (select 1 from email_outbox e where e.invoice_id = i.id and e.template = 'payment_reminder') as told from invoices i join subscriptions s on s.id = i.subscription_id
            where i.kind = 'invoice' and i.status = 'issued' and i.source = 'automatic' and i.due_on < %(d)s and s.status = 'active' and s.origin = 'payment' and {LIVE_HOLDER}
              and not exists (select 1 from payments p where p.invoice_id = i.id and p.status in ('started','paid')) limit 500""", d=invoices.today())  # noqa: S608
        soon = [s for s in await db.all(invoices.PLANS + f" where s.status = 'active' and s.origin = 'payment' and s.billing_interval = 'year' and s.auto_renew and s.card_id is not null and s.ends_at is null and {LIVE_HOLDER}")]  # noqa: S608
    n, faults = 0, Faults()

    async def unpaid_plan(db: Db, i: dict[str, Any]) -> None:
        nonlocal n
        inv = await invoices.lock(db, i["id"])
        if not inv or inv["status"] != "issued":
            return
        if invoices.today() > last_chance(inv):
            await end_now(db, i["sub"], "The plan ended because this period was not paid. Nothing is owed.")
            plan = await db.val("select name from subscription_plans where code = %(c)s", c=i["plan_code"])
            await invoices.tell(db, inv, "plan_ended", f"Your {plan} plan has ended", {"plan": plan}, attach=False, link=path(inv))
            n += 1
        elif not i["told"]:
            await invoices.tell(db, inv, "payment_reminder", f"Invoice {inv['number']} is not paid yet", {"total": invoices.cash(inv["total_minor"] - inv["credited_minor"], inv["currency"]), "due": invoices.nice(inv["due_on"]), "until": invoices.nice(last_chance(inv))})
            n += 1

    async def renews_soon(db: Db, s: dict[str, Any]) -> None:
        nonlocal n
        on = await next_day(db, s)
        if not on - timedelta(days=14) <= invoices.today() or s["renewal_notice_for"] == on:
            return
        await db.run("update subscriptions set renewal_notice_for = %(d)s where id = %(s)s", d=on, s=s["id"])
        total = invoices.cash(await renewal_total(db, s, on), "ZAR")
        card = await db.val("select last4 from payment_cards where id = %(c)s", c=s["card_id"])
        await invoices.tell(db, {**s, "number": ""}, "plan_renews", f"Your {s['plan']} plan renews on {invoices.nice(on)}", {"plan": s["plan"], "date": invoices.nice(on), "total": total, "card": card or "····"}, attach=False, link=path(s))
        n += 1
    await each(faults, "unpaid invoice", unpaid, unpaid_plan)
    await each(faults, "yearly plan", soon, renews_soon)
    faults.report()
    return n


async def forget_cards() -> int:
    async with transaction() as db:
        gone = await db.all("select id, token from payment_cards where removed_at is not null limit 100")
    n = 0
    for c in gone:
        try:
            await paystack.forget_card(c["token"])
        except paystack.Unsure:
            continue
        async with transaction() as db:
            await db.run("delete from payment_cards where id = %(i)s", i=c["id"])
        n += 1
    return n


async def run() -> int:
    """Every minute, in this order: first learn what happened, then act on it."""
    if not settings().payments_ready:
        return 0
    return await follow() + await collect() + await send_refunds() + await forget_cards()

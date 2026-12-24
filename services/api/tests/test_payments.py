"""Paying online, against a stand-in for Paystack: nobody pays twice, nothing is believed that Paystack doesn't confirm, and what arrives is never lost."""
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import psycopg
import pytest

from app import invoices, payments, paystack, privacy
from app.config import Settings, settings
from app.db import transaction
from scripts import stand_in_paystack as bank

from .conftest import Person, member, organisation, sign_up, sql, staff
from .test_invoices import COMPANY, vat


def visitor() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=bank.app), base_url="http://bank")


@pytest.fixture
async def boss():
    return await staff("super_admin")


@pytest.fixture
async def shop(boss, monkeypatch):
    """Plans are on sale and the stand-in answers in place of Paystack."""
    s = settings()
    for k, v in (("paystack_secret_key", "sk_test_x"), ("paystack_webhook_secret", bank.SECRET), ("paystack_url", "http://bank")):
        monkeypatch.setattr(s, k, v)
    monkeypatch.setattr(paystack, "httpx", SimpleNamespace(HTTPError=httpx.HTTPError, AsyncClient=lambda **kw: visitor()))
    async def lost(event, data): ...
    monkeypatch.setattr(bank, "tell", lost)  # messages get lost here unless a test sends one
    await boss.put("/admin/invoices/company", {**COMPANY, "vat_number": "4000000000"})
    await vat("included")
    await sql("update subscription_plans set indicative = false where code in ('professional','business') returning 1")
    await boss.put("/admin/flags/billing", {"enabled": True, "reason": "Test of paying"})
    yield boss
    await sql("update feature_flags set enabled = false where key = 'billing' returning 1")
    await sql("update subscription_plans set indicative = true returning 1")
    await sql("update subscriptions set status = 'ended', founding_number = null returning 1")
    await sql("update billing_details set legal_name = null, registration_number = null, address = null, vat_number = null, bank_name = null, bank_account_name = null, bank_account_number = null, bank_branch_code = null returning 1")
    await vat("undecided")


async def pay(url: str, how: str = "card") -> str:
    async with visitor() as c:
        r = await c.post(f"/pay/{url.rsplit('/', 1)[-1]}", data={"how": how})
    return r.headers["location"].rsplit("=", 1)[-1]


async def buy(p: Person, base: str = "/me", plan: str = "professional", total: int = 9900, how: str = "card", interval: str = "month", renew: bool = True) -> dict:
    ref = await pay((await p.post(f"{base}/plan/checkout", {"plan_code": plan, "interval": interval, "renew": renew, "total_minor": total}))["url"], how)
    return {**await p.get(f"/payments/{ref}"), "ref": ref}


async def pays(**kw) -> list[dict]:
    return await sql(f"select * from payments where {' and '.join(f'{k} = %({k})s' for k in kw)} order by created_at", **kw)


async def a_month_later() -> None:
    """Moves every bought plan back, so its next period has started, and makes the invoice for it."""
    async with transaction() as db:
        await db.run("set local session_replication_role = replica")
        await db.run("update invoices set period_start = period_start - 400 where source = 'automatic'")
        await db.run("update subscriptions set starts_at = starts_at - interval '32 days', ends_at = ends_at - interval '32 days' where status = 'active' and origin = 'payment'")
    await invoices.bill_plans()


async def age(days: int) -> None:
    async with transaction() as db:
        await db.run("set local session_replication_role = replica")
        await db.run("update payments set created_at = created_at - make_interval(days => %(d)s), updated_at = updated_at - make_interval(days => %(d)s)", d=days)
        await db.run("update invoices set issued_on = issued_on - %(d)s, due_on = due_on - %(d)s where status = 'issued'", d=days)


async def test_buying_a_plan_gives_it_with_a_paid_invoice_and_keeps_the_card(shop):
    p = await sign_up()
    page = await p.get("/me/plan")
    offer = page["pay"]["choices"][0]
    assert offer["code"] == "professional" and offer["prices"]["month"] == {"net_minor": 8609, "vat_minor": 1291, "total_minor": 9900} and offer["prices"]["year"]["total_minor"] == 99000 and page["pay"]["test"]
    r = await buy(p)
    assert (r["status"], r["settled"], r["waits"], r["plan"], r["invoice_status"]) == ("paid", True, False, "Professional", "paid")
    after = await p.get("/me/plan")
    assert after["plan"]["code"] == "professional" and after["pay"]["card"]["last4"] == "4081" and after["pay"]["paid"]["auto_renew"] and after["pay"]["paid"]["next_minor"] == 9900 and after["pay"]["choices"] == []
    assert "token" not in json.dumps(after) and "AUTH_" not in json.dumps(after)
    v = await p.get(f"/invoices/{r['invoice_id']}")
    assert v["stamp"] == "Paid" and not v["pay_online"]
    mails = await sql("select template from email_outbox where invoice_id = %(i)s", i=r["invoice_id"])
    assert [m["template"] for m in mails] == ["invoice_paid"]  # one email, not two
    row = (await pays(reference=r["ref"]))[0]
    assert row["fee_minor"] == round(9900 * .029 * 1.15) + 115 and row["test"]
    await p.get(f"/payments/{r['ref']}")
    await payments.look(r["ref"])
    assert len(await sql("select 1 from invoices where user_id = %(u)s", u=p.id)) == 1  # asking again changes nothing


async def test_pressing_twice_opens_one_payment_and_a_second_plan_is_refused(shop):
    p = await sign_up()
    body = {"plan_code": "professional", "interval": "month", "renew": True, "total_minor": 9900}
    a, b = await p.post("/me/plan/checkout", body), await p.post("/me/plan/checkout", body)
    assert a["url"] == b["url"]
    other = (await p.post("/me/plan/checkout", {**body, "renew": False}))["url"]  # another way of paying is another payment
    ref = await pay(a["url"])
    assert (await p.get(f"/payments/{ref}"))["settled"]
    assert (await p.call("POST", "/me/plan/checkout", body)).json()["error"]["code"] == "has_plan"
    late = await p.get(f"/payments/{await pay(other, 'eft')}")
    assert (late["status"], late["settled"], late["waits"]) == ("paid", False, True)  # the money is on record and a person gives it back
    desk = await shop.get("/admin/payments?show=look")
    mine = next(x for x in desk["items"] if x["status"] == "paid" and "already had a paid plan" in x["problem"])
    assert (await shop.get("/admin/dashboard"))["queues"]["payments"] >= 1
    await shop.post(f"/admin/payments/{mine['id']}/refund", {"note": "Paid twice"})
    d = await shop.get(f"/admin/payments/{mine['id']}")
    assert d["refunds"][0]["credit_note"] is None and d["problem"] is None and (await p.get("/me/plan"))["plan"]["code"] == "professional"


async def test_only_a_decided_price_can_be_bought_and_only_at_the_price_shown(shop):
    p, owner = await sign_up(), await sign_up()
    org = await organisation(owner)
    for body, code in (({"total_minor": 9800}, "price_changed"), ({"plan_code": "business"}, "not_found"), ({"plan_code": "nothing"}, "not_found")):
        assert (await p.call("POST", "/me/plan/checkout", {"plan_code": "professional", "interval": "month", "renew": False, "total_minor": 9900, **body})).json()["error"]["code"] == code
    for plan in ("corporate", "institution"):
        assert (await owner.call("POST", f"/organisations/{org}/plan/checkout", {"plan_code": plan, "interval": "month", "renew": False, "total_minor": 250000})).json()["error"]["code"] == "by_agreement"
    await vat("excluded")
    offer = (await owner.get(f"/organisations/{org}/billing"))["pay"]["choices"][0]["prices"]
    assert offer["month"]["total_minor"] == 45885 and offer["year"]["total_minor"] == 458850
    await vat("included")


async def test_the_browser_and_the_message_are_not_believed(shop, anon):
    p, thief = await sign_up(), await sign_up()
    url = (await p.post("/me/plan/checkout", {"plan_code": "professional", "interval": "month", "renew": True, "total_minor": 9900}))["url"]
    ref = (await pays(checkout_url=url))[0]["reference"]
    assert (await p.get(f"/payments/{ref}"))["status"] == "started" and (await thief.call("GET", f"/payments/{ref}")).status_code == 404
    body = json.dumps({"event": "charge.success", "data": {"reference": ref, "amount": 9900, "status": "success"}}).encode()
    send = lambda headers, b=body: anon.http.post("/webhooks/paystack", content=b, headers=headers)  # noqa: E731
    now = datetime.now(UTC).timestamp()
    for headers in ({}, bank.signed(body, "whsec_other"), bank.signed(body, at=now - 900), {"paystack-signature": "t=²,v1=a:b".encode()}, bank.signed(b"{}")):
        assert (await send(headers)).status_code == 401
    assert (await send(bank.signed(body))).status_code == 200 and (await pays(reference=ref))[0]["status"] == "started"  # rightly signed, but Paystack itself says it isn't paid
    await pay(url)
    old = bank.signed(body)
    old["paystack-signature"] = old["paystack-signature"].replace(",v1=", ",v1=whk_old:00,v1=")  # two secrets while one is being replaced
    for _ in range(2):
        assert (await send(old)).status_code == 200
    assert (await pays(reference=ref))[0]["settled"] and len(await sql("select 1 from subscriptions where user_id = %(u)s", u=p.id)) == 1


async def test_another_amount_is_recorded_but_gives_nothing(shop):
    p = await sign_up()
    url = (await p.post("/me/plan/checkout", {"plan_code": "professional", "interval": "month", "renew": True, "total_minor": 9900}))["url"]
    ref = (await pays(checkout_url=url))[0]["reference"]
    bank.payments[ref]["amount"] = 100
    await pay(url)
    r = await p.get(f"/payments/{ref}")
    assert r["status"] == "paid" and r["waits"] and not r["settled"] and (await p.get("/me/plan"))["plan"]["code"] == "explorer"


async def test_an_organisation_pays_an_invoice_and_only_the_right_people_can(shop):
    owner = await sign_up()
    org = await organisation(owner)
    sales = await member(owner, org, "readonly")
    iid = (await shop.post("/admin/invoices", {"organisation_id": org, "lines": [{"description": "Training", "unit_minor": 50000}]}))["id"]
    await shop.post(f"/admin/invoices/{iid}/send")
    assert (await owner.get(f"/invoices/{iid}"))["pay_online"]
    for who in (sales, await sign_up(), shop):
        assert (await who.call("POST", f"/invoices/{iid}/pay", {})).status_code in (403, 404)
    ref = await pay((await owner.post(f"/invoices/{iid}/pay", {"keep_card": True}))["url"], "eft")
    assert (await owner.get(f"/payments/{ref}"))["settled"] and (await sql("select paid_how from invoices where id = %(i)s", i=iid))[0]["paid_how"] == "online"
    assert (await owner.call("POST", f"/invoices/{iid}/pay", {})).status_code == 409
    assert (await shop.call("POST", f"/admin/invoices/{iid}/not-paid", {"note": "Wrong one"})).json()["error"]["code"] == "paid_online"
    assert (await shop.call("POST", f"/admin/invoices/{iid}/credit", {"note": "Wrong one"})).json()["error"]["code"] == "paid_online"
    assert not await sql("select 1 from payment_cards where organisation_id = %(o)s", o=org)


async def test_a_bank_transfer_and_an_online_payment_for_one_invoice(shop):
    owner = await sign_up()
    org = await organisation(owner)
    iid = (await shop.post("/admin/invoices", {"organisation_id": org, "lines": [{"description": "Training", "unit_minor": 50000}]}))["id"]
    await shop.post(f"/admin/invoices/{iid}/send")
    url = (await owner.post(f"/invoices/{iid}/pay", {}))["url"]
    await shop.post(f"/admin/invoices/{iid}/paid", {"paid_on": str(invoices.today())})
    r = await owner.get(f"/payments/{await pay(url)}")
    assert r["status"] == "paid" and r["waits"] and not r["settled"]


async def test_renewal_is_charged_once_and_a_lost_answer_is_not_a_second_charge(shop, monkeypatch):
    p = await sign_up()
    await buy(p)
    await a_month_later()
    due = await sql("select id from invoices where user_id = %(u)s and status = 'issued'", u=p.id)
    assert len(due) == 1 and not await sql("select 1 from email_outbox where invoice_id = %(i)s", i=due[0]["id"])  # the receipt follows in minutes
    charge = paystack.charge

    async def cut(*a):
        await charge(*a)
        raise paystack.Unsure("the line went dead")
    async def silent(_):
        raise paystack.Unsure("still dead")
    verify = paystack.verify
    monkeypatch.setattr(paystack, "charge", cut)
    monkeypatch.setattr(paystack, "verify", silent)
    assert await payments.collect() == 1 and await payments.collect() == 0  # we don't know, so we wait
    assert (await p.call("POST", f"/invoices/{due[0]['id']}/pay", {})).json()["error"]["code"] == "being_paid"
    monkeypatch.setattr(paystack, "verify", verify)
    async with transaction() as db:
        await db.run("set local session_replication_role = replica")
        await db.run("update payments set created_at = created_at - interval '5 minutes', updated_at = created_at - interval '5 minutes' where status = 'started'")
    await payments.follow()
    rows = await pays(origin="renewal", invoice_id=due[0]["id"])
    assert len(rows) == 1 and rows[0]["settled"] and await payments.collect() == 0
    assert (await sql("select status from invoices where id = %(i)s", i=due[0]["id"]))[0]["status"] == "paid"


async def test_a_refused_card_is_tried_four_times_then_the_plan_ends_without_debt(shop):
    p = await sign_up()
    await buy(p, how="weak")
    await a_month_later()
    iid = (await sql("select id from invoices where user_id = %(u)s and status = 'issued'", u=p.id))[0]["id"]
    tries = 0
    for _ in range(10):
        tries += await payments.collect()
        await age(1)
    assert tries == 4 and all(x["failure"] == "Insufficient funds" for x in await pays(invoice_id=iid))
    assert await payments.late() == 1 and await payments.late() == 0  # one reminder
    assert (await p.get("/me/plan"))["plan"]["code"] == "professional"
    await age(6)
    assert await payments.late() == 1
    assert (await p.get("/me/plan"))["plan"]["code"] == "explorer" and (await sql("select status from invoices where id = %(i)s", i=iid))[0]["status"] == "credited"
    sent = [r["template"] for r in await sql("select template from email_outbox where user_id = %(u)s and stream = 'billing' order by created_at", u=p.id)]
    assert sent.count("payment_failed") == 4 and sent.count("payment_reminder") == 1 and sent.count("plan_ended") == 1


async def test_a_member_rescues_a_failed_renewal_with_another_card(shop):
    p = await sign_up()
    await buy(p, how="weak")
    await a_month_later()
    await payments.collect()
    iid = (await p.get("/me/plan"))["pay"]["open_invoice"]["id"]
    ref = await pay((await p.post(f"/invoices/{iid}/pay", {"keep_card": True}))["url"], "card")
    assert (await p.get(f"/payments/{ref}"))["settled"] and (await p.get("/me/plan"))["pay"]["card"]["last4"] == "4081"
    old = (await sql("select token from payment_cards where user_id = %(u)s and removed_at is not null", u=p.id))[0]["token"]
    await payments.forget_cards()
    assert old in bank.gone and len(await sql("select 1 from payment_cards where user_id = %(u)s", u=p.id)) == 1


async def test_a_saved_card_is_never_charged_more_than_before(shop):
    p = await sign_up()
    await buy(p)
    await sql("update subscription_plans set price_minor = 19900 where code = 'professional' returning 1")
    try:
        await a_month_later()
        assert (await sql("select total_minor from invoices where user_id = %(u)s and status = 'issued'", u=p.id))[0]["total_minor"] == 9900  # whoever pays keeps the price they agreed to
        await payments.collect()
        await vat("excluded")
        await a_month_later()
        inv = (await sql("select id, total_minor from invoices where user_id = %(u)s and status = 'issued'", u=p.id))[0]
        assert inv["total_minor"] == 11385 and await payments.collect() == 0
        assert [m["template"] for m in await sql("select template from email_outbox where invoice_id = %(i)s", i=inv["id"])] == ["invoice_issued"]  # they decide themselves
    finally:
        await sql("update subscription_plans set price_minor = 9900 where code = 'professional' returning 1")
        await vat("included")


async def test_stopping_keeps_the_paid_days_and_can_be_undone(shop):
    p = await sign_up()
    await buy(p)
    async with transaction() as db:  # past the seven days
        await db.run("update subscriptions set starts_at = starts_at - interval '10 days' where user_id = %(u)s", u=p.id)
    assert (await p.call("POST", "/me/plan/cancel", {"money_back": True})).json()["error"]["code"] == "too_late"
    assert await p.post("/me/plan/cancel") == {"ended": False, "refund_minor": 0}
    s = await p.get("/me/plan")
    assert s["plan"]["code"] == "professional" and s["pay"]["paid"]["last_day"] and s["pay"]["paid"]["next_on"] is None
    assert (await p.call("POST", "/me/plan/checkout", {"plan_code": "professional", "interval": "year", "renew": True, "total_minor": 99000})).json()["error"]["code"] == "still_running"
    await p.post("/me/plan/continue")
    assert (await p.get("/me/plan"))["pay"]["paid"]["next_on"]
    await p.post("/me/plan/cancel")
    await a_month_later()
    assert not await sql("select 1 from invoices where user_id = %(u)s and status = 'issued'", u=p.id) and (await p.get("/me/plan"))["plan"]["code"] == "explorer"


async def test_seven_days_to_change_your_mind(shop):
    p = await sign_up()
    r = await buy(p)
    assert await p.post("/me/plan/cancel", {"money_back": True}) == {"ended": True, "refund_minor": 9900}
    assert (await p.get("/me/plan"))["plan"]["code"] == "explorer"
    refund = (await sql("select r.*, i.total_minor as credited, i.vat_minor from refunds r join payments p on p.id = r.payment_id join invoices i on i.id = r.credit_note_id where p.reference = %(r)s", r=r["ref"]))[0]
    assert (refund["status"], refund["credited"], refund["vat_minor"], refund["kind"]) == ("queued", 9900, 1291, "cooling_off")
    await payments.send_refunds()
    assert (await sql("select status from refunds where id = %(i)s", i=refund["id"]))[0]["status"] == "pending"
    assert await sql("select 1 from email_outbox where user_id = %(u)s and template = 'refund_sent'", u=p.id)
    await payments.look_refunds(r["ref"], None)
    assert (await sql("select status from refunds where id = %(i)s", i=refund["id"]))[0]["status"] == "processed"
    assert (await buy(p))["settled"]  # and they may come back


async def test_a_refund_is_sent_once_even_when_the_answer_is_lost(shop, monkeypatch):
    p = await sign_up()
    pid = (await pays(reference=(await buy(p))["ref"]))[0]["id"]
    await shop.post(f"/admin/payments/{pid}/refund", {"amount_minor": 4000, "note": "Goodwill"})
    call = paystack.call

    async def cut(method, path, *a, **kw):
        out = await call(method, path, *a, **kw)
        if method == "POST" and path == "/refund":
            raise paystack.Unsure("the line went dead")
        return out
    monkeypatch.setattr(paystack, "call", cut)
    await payments.send_refunds()
    monkeypatch.setattr(paystack, "call", call)
    await payments.send_refunds()
    mine = [r for r in bank.refunds.values() if r["_of"] == (await pays(id=pid))[0]["reference"]]
    assert len(mine) == 1 and (await shop.get(f"/admin/payments/{pid}"))["refunds"][0]["status"] == "processed"
    assert (await shop.call("POST", f"/admin/payments/{pid}/refund", {"amount_minor": 6000, "note": "Too much"})).status_code == 422
    await shop.post(f"/admin/payments/{pid}/refund", {"end_plan": True, "note": "The rest"})
    assert (await p.get("/me/plan"))["plan"]["code"] == "explorer"
    with pytest.raises(psycopg.errors.CheckViolation):
        await sql("insert into refunds (payment_id, reference, amount_minor, reason) values (%(p)s, 'x', 1, 'x') returning 1", p=pid)


async def test_a_refused_refund_waits_for_a_person_and_can_be_sent_again(shop):
    p = await sign_up()
    ref = (await buy(p))["ref"]
    pid = (await pays(reference=ref))[0]["id"]
    held = bank.payments.pop(ref)
    await shop.post(f"/admin/payments/{pid}/refund", {"note": "Service was down"})
    await payments.send_refunds()
    d = await shop.get(f"/admin/payments/{pid}")
    assert d["refund_stuck"] and d["refunds"][0]["status"] == "failed"
    bank.payments[ref] = held
    await shop.post(f"/admin/payments/{pid}/refunds/{d['refunds'][0]['id']}/again")
    await payments.send_refunds()
    d = await shop.get(f"/admin/payments/{pid}")
    assert not d["refund_stuck"] and d["refunds"][1]["status"] == "pending" and d["refunds"][1]["credit_note"] == d["refunds"][0]["credit_note"] and d["returned_minor"] == 9900


async def test_disputes_reach_finance_with_the_day_to_answer(shop, anon):
    p, money = await sign_up(), await staff("finance_manager")
    ref = (await buy(p))["ref"]

    async def message(event, data):
        body = json.dumps({"event": event, "data": {"transaction": {"reference": ref}, **data}}).encode()
        assert (await anon.http.post("/webhooks/paystack", content=body, headers=bank.signed(body))).status_code == 200
    await message("charge.dispute.create", {"dueAt": "2027-01-05T10:00:00.000Z"})
    d = next(x for x in (await money.get("/admin/payments?show=look"))["items"] if x["reference"] == ref)
    assert d["dispute"] == "open" and "5 January 2027" in (await money.get("/me/notifications"))["items"][0]["body"]
    await message("charge.dispute.resolve", {"resolution": "merchant-accepted"})
    await money.post(f"/admin/payments/{d['id']}/refund", {"outside": True, "end_plan": True, "note": "Lost the dispute"})
    d = await money.get(f"/admin/payments/{d['id']}")
    assert d["problem"] is None and d["refunds"][0]["status"] == "processed" and d["refunds"][0]["credit_note"] and ref not in {r["_of"] for r in bank.refunds.values()}


async def test_a_closed_account_is_never_charged_and_its_card_is_forgotten(shop):
    p = await sign_up()
    await buy(p)
    await a_month_later()
    await sql("insert into data_requests (user_id, kind, status, due_at) values (%(u)s, 'deletion', 'scheduled', now() + interval '10 days') returning 1", u=p.id)
    assert await payments.collect() == 0
    token = (await sql("select token from payment_cards where user_id = %(u)s", u=p.id))[0]["token"]
    async with transaction() as db:
        await privacy.delete_account(db, p.id)
    await payments.forget_cards()
    assert token in bank.gone and not await sql("select 1 from payment_cards where user_id = %(u)s", u=p.id)
    assert not await sql("select 1 from subscriptions where user_id = %(u)s and status = 'active'", u=p.id) and len(await pays(user_id=p.id)) == 1


async def test_yearly_members_hear_two_weeks_before(shop):
    p = await sign_up()
    await buy(p, interval="year", total=99000)
    assert await payments.late() == 0
    async with transaction() as db:
        await db.run("update subscriptions set starts_at = starts_at - interval '355 days' where user_id = %(u)s", u=p.id)
    assert await payments.late() == 1 and await payments.late() == 0
    text = (await sql("select body_text from email_outbox where user_id = %(u)s and template = 'plan_renews'", u=p.id))[0]["body_text"]
    assert "R990.00" in text and "4081" in text


async def test_paid_before_the_invoice_could_be_made_is_not_charged_again(shop):
    p = await sign_up()
    url = (await p.post("/me/plan/checkout", {"plan_code": "professional", "interval": "month", "renew": True, "total_minor": 9900}))["url"]
    await sql("update billing_details set bank_name = null returning 1")
    r = await p.get(f"/payments/{await pay(url)}")
    assert r["status"] == "paid" and r["waits"] and r["invoice_id"] is None and (await p.get("/me/plan"))["plan"]["code"] == "professional"
    await sql("update billing_details set bank_name = 'Test Bank' returning 1")
    iid = (await sql("select id from invoices where user_id = %(u)s", u=p.id))[0]["id"]
    await shop.post(f"/admin/invoices/{iid}/send")
    assert (await sql("select status from invoices where id = %(i)s", i=iid))[0]["status"] == "paid" and await payments.collect() == 0 and not await pays(user_id=p.id, problem="x")


async def test_a_page_left_open_ends_after_a_day_but_late_money_still_counts(shop):
    p = await sign_up()
    url = (await p.post("/me/plan/checkout", {"plan_code": "professional", "interval": "month", "renew": True, "total_minor": 9900}))["url"]
    ref = (await pays(checkout_url=url))[0]["reference"]
    assert (await p.get(f"/payments/{await pay(url, 'no')}"))["status"] == "failed"
    await age(2)
    await payments.follow()
    await pay(url)
    await payments.look(ref)
    assert (await pays(reference=ref))[0]["settled"]


async def test_records_of_money_cannot_be_changed(shop):
    p = await sign_up()
    pid = (await pays(reference=(await buy(p))["ref"]))[0]["id"]
    for q in ("update payments set received_minor = 1 where id = %(p)s returning 1", "update payments set status = 'failed' where id = %(p)s returning 1", "delete from payments where id = %(p)s returning 1"):
        with pytest.raises(psycopg.errors.CheckViolation):
            await sql(q, p=pid)
    async with transaction() as db:
        await db.become_user(p.id, False)
        assert await db.val("select count(*) from payments") == 1
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await db.val("select count(*) from payment_cards")


async def test_plans_go_on_sale_only_when_people_can_really_pay(boss, monkeypatch):
    await boss.put("/admin/invoices/company", {**COMPANY, "vat_number": "4000000000"})
    await vat("included")
    try:
        ask = {"enabled": True, "reason": "Trying to sell"}
        assert (await boss.call("PUT", "/admin/flags/billing", ask)).json()["error"]["code"] == "payments_not_ready"
        monkeypatch.setattr(settings(), "paystack_secret_key", "sk_test_x")
        monkeypatch.setattr(settings(), "paystack_webhook_secret", "whsec_x")
        assert (await boss.call("PUT", "/admin/flags/billing", ask)).json()["error"]["code"] == "no_plan_to_sell"
    finally:
        await vat("undecided")
        await sql("update billing_details set legal_name = null, registration_number = null, address = null, vat_number = null, bank_name = null, bank_account_name = null, bank_account_number = null, bank_branch_code = null returning 1")


@pytest.mark.parametrize(("environment", "key", "ready"), [("production", "sk_live_x", True), ("production", "sk_test_x", False), ("staging", "sk_live_x", False), ("staging", "sk_test_x", True), ("staging", "", False)])
def test_real_money_only_in_production(environment, key, ready):
    assert Settings(environment=environment, paystack_secret_key=key, paystack_webhook_secret="w").payments_ready is ready

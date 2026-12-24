"""Invoices: numbers without gaps, VAT to the cent, nothing sent before the company details are there, and money stays private."""
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

from app import invoices, jobs, privacy
from app.db import transaction

from .conftest import member, organisation, sign_up, sql, staff

COMPANY = {"legal_name": "Test Only (Pty) Ltd", "registration_number": "2026/000000/07", "address": "1 Test Street\nJohannesburg\n2001", "bank_name": "Test Bank", "bank_account_name": "Test Only", "bank_account_number": "000000000", "bank_branch_code": "000000", "payment_days": 7}
LINE = {"description": "Business plan, one month", "quantity": 1, "unit_minor": 39900}


async def vat(rule: str) -> None:
    await sql("update system_settings set value = value || jsonb_build_object('vat', %(r)s::text) where key = 'pricing' returning 1", r=rule)


@pytest.fixture
async def boss():
    return await staff("super_admin")


@pytest.fixture
async def ready(boss):
    """The company details are filled in and VAT is decided, only for this test."""
    await boss.put("/admin/invoices/company", {**COMPANY, "vat_number": "4000000000"})
    await vat("not_registered")
    yield boss
    await sql("update billing_details set legal_name = null, registration_number = null, address = null, vat_number = null, bank_name = null, bank_account_name = null, bank_account_number = null, bank_branch_code = null returning 1")
    await vat("undecided")


async def draft(boss, org: str, **kw) -> str:
    return (await boss.post("/admin/invoices", {"organisation_id": org, "lines": [LINE], **kw}))["id"]


async def row(iid: str) -> dict:
    return (await sql("select * from invoices where id = %(i)s", i=iid))[0]


@pytest.mark.parametrize(("rule", "price", "net", "tax", "total"), [("included", 9900, 8609, 1291, 9900), ("excluded", 9900, 9900, 1485, 11385), ("not_registered", 9900, 9900, 0, 9900), ("undecided", 9900, 9900, 0, 9900), ("excluded", 10, 10, 2, 12), ("included", 1, 1, 0, 1)])
def test_vat_to_the_cent(rule, price, net, tax, total):
    assert invoices.amounts([{"amount_minor": price}], rule, 15, "standard") == {"net_minor": net, "vat_minor": tax, "total_minor": total}


def test_periods_follow_the_day_someone_joined():
    s = {"starts_at": datetime(2026, 1, 31, 9, tzinfo=UTC), "billing_interval": "month", "plan_interval": "month", "plan": "Business", "locked_price_minor": None, "price_minor": 39900}
    line, first, end = invoices.plan_line(s, 2, date(2026, 3, 5))
    assert (first, end, line["unit_minor"]) == (date(2026, 2, 28), date(2026, 3, 30), 39900)
    line, first, end = invoices.plan_line({**s, "billing_interval": "year", "locked_price_minor": 9900}, 2, date(2027, 1, 30))
    assert (first, end, line["unit_minor"]) == (date(2026, 1, 31), date(2027, 1, 30), 99000)  # ten months at the kept price
    assert invoices.plan_line(s, 2, date(2026, 1, 31))[1] == date(2026, 1, 31)
    assert invoices.plan_line({**s, "starts_at": datetime(2026, 1, 31, 23, tzinfo=UTC)}, 2, date(2026, 2, 1))[1] == date(2026, 2, 1)  # already February in South Africa


async def test_nothing_is_sent_before_the_company_details_are_there(boss):
    owner = await sign_up()
    org = await organisation(owner)
    iid = await draft(boss, org)
    d = await boss.get(f"/admin/invoices/{iid}")
    assert d["paper"]["stamp"] == "Draft" and "[not filled in yet]" in d["paper"]["seller"]["name"] and len(d["blockers"]) == 8
    r = await boss.call("POST", f"/admin/invoices/{iid}/send", {})
    assert r.status_code == 409 and "registered company name" in r.json()["error"]["message"]
    assert (await row(iid))["number"] is None
    assert (await owner.get(f"/organisations/{org}/invoices"))["total"] == 0 and (await owner.call("GET", f"/invoices/{iid}")).status_code == 404  # a draft is for staff only
    assert (await boss.call("GET", f"/invoices/{iid}/pdf")).content.startswith(b"%PDF-")
    await vat("not_registered")
    try:
        assert (await boss.call("PUT", "/admin/flags/billing", {"enabled": True, "reason": "Trying to sell"})).json()["error"]["code"] == "invoices_not_ready"
    finally:
        await vat("undecided")
    await boss.delete(f"/admin/invoices/{iid}")


async def test_numbers_have_no_gaps_and_a_sent_invoice_never_changes(ready):
    org = await organisation(await sign_up())
    a, b, c = [await draft(ready, org) for _ in range(3)]
    empty = await draft(ready, org, lines=[{"description": "Nothing", "unit_minor": 0}])
    first = (await ready.post(f"/admin/invoices/{a}/send"))["number"]
    assert (await ready.call("POST", f"/admin/invoices/{empty}/send", {})).status_code == 409  # a refused invoice uses no number
    await ready.delete(f"/admin/invoices/{b}")
    second = (await ready.post(f"/admin/invoices/{c}/send"))["number"]
    assert int(second[-5:]) == int(first[-5:]) + 1 and first.startswith(f"AFX-{invoices.today().year}-")
    assert (await ready.call("PUT", f"/admin/invoices/{a}", {"lines": [LINE]})).status_code == 409 and (await ready.call("DELETE", f"/admin/invoices/{a}")).status_code == 409
    for change in ("update invoices set total_minor = 1 where id = %(i)s returning 1", "update invoices set buyer = '{}' where id = %(i)s returning 1", "update invoices set number = null, status = 'draft' where id = %(i)s returning 1", "delete from invoices where id = %(i)s returning 1"):
        with pytest.raises(psycopg.errors.CheckViolation):
            await sql(change, i=a)
    await ready.put("/admin/invoices/company", {**COMPANY, "legal_name": "Another Name (Pty) Ltd"})
    assert (await ready.get(f"/invoices/{a}"))["seller"]["name"] == COMPANY["legal_name"]


async def test_a_member_gets_the_invoice_and_strangers_do_not(ready):
    owner, stranger = await sign_up(), await sign_up()
    org = await organisation(owner, "Naledi & Söns Ọjà")
    money, sales = await member(owner, org, "finance"), await member(owner, org, "sales")
    details = {"name": "Naledi & Söns Ọjà", "address": "5 Market Road\nDurban", "vat_number": "4999999999", "email": "accounts@example.com", "reference": "PO-7"}
    assert (await sales.call("PUT", f"/organisations/{org}/invoice-details", details)).status_code == 403
    await money.put(f"/organisations/{org}/invoice-details", details)
    iid = await draft(ready, org)
    n = (await ready.post(f"/admin/invoices/{iid}/send"))["number"]
    for p in (owner, money):
        assert (await p.get(f"/organisations/{org}/invoices"))["items"][0]["number"] == n
        v = await p.get(f"/invoices/{iid}")
        assert v["title"] == "Invoice" and v["total"] == ["Total", "R399.00"] and ["Reference", n] in v["pay"] and "PO-7" in str(v["facts"]) and "4999999999" in str(v["buyer"])
        r = await p.call("GET", f"/invoices/{iid}/pdf")
        assert r.headers["content-type"] == "application/pdf" and n in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    assert (await sales.call("GET", f"/organisations/{org}/invoices")).status_code == 403
    for p in (sales, stranger, await staff("support")):
        for path in (f"/invoices/{iid}", f"/invoices/{iid}/pdf"):
            assert (await p.call("GET", path)).status_code == 404
    mails = await sql("select * from email_outbox where invoice_id = %(i)s", i=iid)
    assert [(m["to_email"], m["stream"], m["template"]) for m in mails] == [("accounts@example.com", "billing", "invoice_issued")] and n in mails[0]["subject"] and "R399.00" in mails[0]["body_text"]
    assert (await owner.get("/me/notifications"))["items"][0]["link"] == f"/orgs/{org}/invoices/{iid}"


async def test_the_pdf_goes_with_the_email(ready, monkeypatch):
    org = await organisation(await sign_up())
    iid = await draft(ready, org)
    await ready.post(f"/admin/invoices/{iid}/send")
    sent = []

    async def keep(client, row, brand, attached=None):
        sent.append((row, attached))
        return "test"
    monkeypatch.setattr(jobs, "send_email", keep)
    await jobs.emails()
    mine = [a for r, a in sent if str(r["invoice_id"]) == iid]
    assert len(mine) == 1 and mine[0]["filename"].endswith(".pdf") and mine[0]["content"].startswith("JVBERi0")  # "%PDF-" in base64
    assert all(a is None for r, a in sent if not r["invoice_id"])


async def test_vat_rules_of_a_tax_invoice(ready):
    owner = await sign_up()
    org = await organisation(owner)
    await vat("included")
    small = await draft(ready, org)
    await ready.post(f"/admin/invoices/{small}/send")
    v = await ready.get(f"/invoices/{small}")
    assert v["title"] == "Tax invoice" and v["totals"] == [["Total without VAT", "R346.96"], ["VAT at 15%", "R52.04"]] and v["total"][1] == "R399.00" and "VAT number 4000000000" in v["seller"]["lines"]
    big = await draft(ready, org, lines=[{**LINE, "unit_minor": 500001}])
    assert "address" in (await ready.call("POST", f"/admin/invoices/{big}/send", {})).json()["error"]["message"]
    await owner.put(f"/organisations/{org}/invoice-details", {"name": "Big Buyer", "address": "5 Market Road, Durban"})
    await ready.post(f"/admin/invoices/{big}/send")
    dollars = await draft(ready, org, currency="USD")
    assert "in rand" in (await ready.call("POST", f"/admin/invoices/{dollars}/send", {})).json()["error"]["message"]
    assert (await ready.call("PUT", f"/admin/invoices/{dollars}", {"currency": "USD", "lines": [LINE], "vat_mode": "zero"})).status_code == 422
    await ready.put(f"/admin/invoices/{dollars}", {"currency": "USD", "lines": [LINE], "vat_mode": "zero", "vat_reason": "Service to a buyer abroad"})
    await ready.post(f"/admin/invoices/{dollars}/send")
    v = await ready.get(f"/invoices/{dollars}")
    assert v["totals"][1] == ["VAT at 0%", "US$0.00"] and v["total"][1] == "US$399.00" and "Zero-rated: Service to a buyer abroad" in v["notes"]


async def test_credit_notes_add_up_and_payment_can_be_taken_back(ready):
    org = await organisation(await sign_up())
    await vat("excluded")
    iid = await draft(ready, org, lines=[{**LINE, "unit_minor": 9999}])
    await ready.post(f"/admin/invoices/{iid}/send")
    whole = await row(iid)
    await ready.post(f"/admin/invoices/{iid}/credit", {"amount_minor": 3333, "note": "Service was late"})
    assert (await ready.call("POST", f"/admin/invoices/{iid}/credit", {"amount_minor": whole["total_minor"], "note": "Too much now"})).status_code == 409
    assert (await ready.get(f"/invoices/{iid}"))["after"][1] == ["Left to pay", invoices.cash(whole["total_minor"] - 3333, "ZAR")]
    assert (await ready.call("POST", f"/admin/invoices/{iid}/paid", {"paid_on": str(invoices.today() + timedelta(days=1))})).status_code == 422
    await ready.post(f"/admin/invoices/{iid}/paid", {"paid_on": str(invoices.today()), "reference": "Bank line 4"})
    assert (await ready.get(f"/invoices/{iid}"))["stamp"] == "Paid" and (await ready.call("POST", f"/admin/invoices/{iid}/paid", {"paid_on": str(invoices.today())})).status_code == 409
    await ready.post(f"/admin/invoices/{iid}/not-paid", {"note": "Wrong member"})
    assert (await row(iid))["status"] == "issued"
    last = await ready.post(f"/admin/invoices/{iid}/credit", {"note": "The plan was cancelled"})
    notes = await sql("select * from invoices where credits = %(i)s", i=iid)
    assert sum(n["vat_minor"] for n in notes) == whole["vat_minor"] and sum(n["total_minor"] for n in notes) == whole["total_minor"] and all(n["net_minor"] + n["vat_minor"] == n["total_minor"] for n in notes)
    assert (await row(iid))["status"] == "credited" and last["number"].startswith("AFX-CN-")
    v = await ready.get(f"/invoices/{last['id']}")
    assert v["title"] == "Credit note" and v["pay"] is None and "Reason: The plan was cancelled" in v["notes"]
    assert (await ready.call("POST", f"/admin/invoices/{iid}/send", {})).status_code == 409


async def test_who_may_do_what(boss):
    helper, ceo, money, org = await staff("support"), await staff("chief_executive"), await staff("finance_manager"), await organisation(await sign_up())
    iid = await draft(money, org)
    await ceo.get(f"/admin/invoices/{iid}")
    for method, path, body in (("GET", "", None), ("POST", "/send", {}), ("POST", "/paid", {"paid_on": str(invoices.today())}), ("POST", "/credit", {"note": "Not my job"}), ("PUT", "", {"lines": [LINE]}), ("DELETE", "", None)):
        assert (await helper.call(method, f"/admin/invoices/{iid}{path}", body)).status_code == 403
    assert (await money.call("PUT", "/admin/invoices/company", COMPANY)).status_code == 403  # the bank account belongs to the owner alone
    boss.ago = 7200
    assert (await boss.call("PUT", "/admin/invoices/company", COMPANY)).json()["error"]["code"] == "confirm_sign_in"
    boss.ago = 0
    assert (await boss.call("PUT", "/admin/invoices/company", {**COMPANY, "vat_number": "123"})).status_code == 422
    await money.delete(f"/admin/invoices/{iid}")


async def test_a_new_bank_account_is_reported_to_the_owner(ready):
    await sql("delete from email_outbox where to_email = %(e)s returning 1", e=ready.email)
    await ready.put("/admin/invoices/company", {**COMPANY, "payment_days": 14})
    assert not await sql("select 1 from email_outbox where to_email = %(e)s", e=ready.email)
    await ready.put("/admin/invoices/company", {**COMPANY, "bank_account_number": "111111111"})
    assert (await sql("select stream from email_outbox where to_email = %(e)s", e=ready.email))[0]["stream"] == "security"
    assert "111111111" not in str(await sql("select changes from audit_logs where action = 'billing.company_changed'"))


async def test_paid_plans_are_billed_once_for_each_period(ready):
    owner, person = await sign_up(), await sign_up()
    org, pilot, far = await organisation(owner), await organisation(owner), await organisation(owner)
    uid = (await person.get("/me"))["id"]
    async with transaction() as db:
        paid = (await db.insert("subscriptions", organisation_id=org, plan_code="business", origin="payment"))["id"]
        mine = (await db.insert("subscriptions", user_id=uid, plan_code="professional", origin="payment"))["id"]
        large = (await db.insert("subscriptions", organisation_id=far, plan_code="corporate", origin="payment"))["id"]
        free = (await db.insert("subscriptions", organisation_id=pilot, plan_code="business"))["id"]
    try:
        assert await invoices.bill_plans() == 0  # plans are not on sale
        await sql("update feature_flags set enabled = true where key = 'billing' returning 1")
        assert await invoices.bill_plans() == 3 and await invoices.bill_plans() == 0
        got = {r["subscription_id"]: r for r in await sql("select * from invoices where source = 'automatic'")}
        assert got[paid]["status"] == got[mine]["status"] == "issued" and got[mine]["total_minor"] == 9900 and free not in got
        assert got[large]["status"] == "draft" and "by agreement" in got[large]["hold"]
        assert (await ready.get("/admin/dashboard"))["queues"]["invoices"] == 1
        assert (await ready.call("DELETE", f"/admin/invoices/{got[large]['id']}")).status_code == 409
        assert (await person.get("/me/invoices"))["items"][0]["what"] == "Professional plan, one month"
        assert (await ready.call("POST", f"/admin/invoices/from-plan/{paid}", {})).status_code == 409
        await ready.post(f"/admin/invoices/from-plan/{free}")
        # Someone who deletes their account leaves the tax record behind, and nothing else.
        await person.put("/me/invoice-details", {"name": "P", "address": "Somewhere 1"})
        async with transaction() as db:
            await privacy.delete_account(db, uid)
        assert (await sql("select count(*) as n from invoices where user_id = %(u)s and kind = 'invoice'", u=uid))[0]["n"] == 1 and not await sql("select 1 from billing_profiles where user_id = %(u)s", u=uid)
    finally:
        await sql("update feature_flags set enabled = false where key = 'billing' returning 1")
        await sql("update subscriptions set status = 'ended', founding_number = null where id = any(%(s)s) returning 1", s=[paid, mine, large, free])

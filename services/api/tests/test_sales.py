"""Merchants invoice their own clients: right sums, own numbers, own bank details, and nobody else can read them."""
import base64
from datetime import timedelta
from decimal import Decimal

import psycopg
import pytest

from app import jobs, mail, sales
from app.db import transaction
from app.invoices import today

from .conftest import member, organisation, sign_up, soon, sql, staff

BANK = {"bank_name": "Test Bank", "bank_account_name": "Test Trader", "bank_account_number": "12345678", "bank_branch_code": "000000"}
DETAILS = {"legal_name": "Test Trader (Pty) Ltd", "registration_number": "2026/000000/07", "address": "1 Test Road\nPolokwane\n0700", "email": "trader@example.com", "vat_registered": False, **BANK}
VAT = {"vat_registered": True, "vat_number": "4000000000"}


def item(price: int, quantity: str = "1", vat: str = "standard", what: str = "Desk") -> dict:
    return {"description": what, "quantity": quantity, "unit_minor": price, "vat": vat}


async def merchant(checked: bool = True, **details):
    boss = await sign_up()
    org = await organisation(boss)
    if checked:
        await sql("update organisations set verification_level = 1 where id = %(o)s returning 1", o=org)
    await boss.put(f"/organisations/{org}/sales/details", {**DETAILS, **details})
    client = (await boss.post(f"/organisations/{org}/sales/clients", {"name": "Bright School", "email": "bursar@example.com", "address": "2 School Lane\nPolokwane"}))["id"]
    return boss, org, client


async def draft(boss, org, client, *lines, **kw) -> str:
    return (await boss.post(f"/organisations/{org}/sales", {"client_id": client, "lines": list(lines) or [item(10000)], **kw}))["id"]


async def row(iid: str) -> dict:
    return (await sql("select * from sales_invoices where id = %(i)s", i=iid))[0]


async def mails(iid: str) -> list[dict]:
    return await sql("select * from email_outbox where sales_invoice_id = %(i)s order by created_at", i=iid)


async def agreed_job(boss, org: str) -> tuple:
    buyer = await sign_up()
    other = await organisation(buyer)
    job = (await boss.post(f"/organisations/{org}/projects", {"side": "contractor", "title": "Desks for a school", "other_org": other}))["id"]
    return buyer, other, job


@pytest.mark.parametrize(("include", "net", "tax", "total"), [(False, 15000, 1500, 16500), (True, 13696, 1304, 15000)])
def test_vat_counts_only_on_the_lines_that_carry_it(include, net, tax, total):
    lines = [sales.line("Tool", Decimal("2.5"), 4000, "standard"), sales.line("Bread", Decimal(1), 3000, "zero"), sales.line("Rent", Decimal(1), 2000, "exempt")]
    assert sales.sums(lines, True, include, 15) == {"net_minor": net, "vat_minor": tax, "total_minor": total}
    assert sales.sums(lines, False, include, 15) == {"net_minor": 15000, "vat_minor": 0, "total_minor": 15000}


def test_part_quantities_round_to_the_nearest_cent():
    assert [sales.line("x", Decimal(q), p, "standard")["amount_minor"] for q, p in (("0.333", 100), ("1.5", 33), ("0.005", 100), ("1000000", 1))] == [33, 50, 1, 1000000]
    assert sales.line("x", Decimal("1000000.000"), 1, "standard")["quantity"] == "1000000"


async def test_an_invoice_from_draft_to_paid():
    boss, org, client = await merchant()
    iid = await draft(boss, org, client, item(125050, "2"), item(9900, vat="zero"), reference="PO-7", note="Thank you for your order.")
    d = await boss.get(f"/client-invoices/{iid}")
    assert d["own"] and d["paper"]["stamp"] == "Draft" and not d["blockers"] and d["paper"]["title"] == "Invoice"
    number = (await boss.post(f"/client-invoices/{iid}/send"))["number"]
    assert number == "INV-00001"
    [m] = await mails(iid)
    assert m["to_email"] == "bursar@example.com" and m["reply_to"] == "trader@example.com" and "R2,600.00" in m["body_text"] and m["link"] is None and m["stream"] == "client"
    b = mail.DEFAULT
    assert "through Afrivexis" in mail.sender(m, b) and "You pay them, not us" in mail.plain(m, b)
    async with transaction() as db:
        from app import invoices
        a = await invoices.attachment(db, m["invoice_id"], m["sales_invoice_id"])
    assert a["filename"] == "invoice-INV-00001.pdf" and base64.b64decode(a["content"]).startswith(b"%PDF-")
    v = (await boss.get(f"/client-invoices/{iid}"))["paper"]
    assert ["Reference", number] in v["pay"] and ["Your reference", "PO-7"] in v["facts"] and "does not handle this payment" in v["pay_note"] and any("not registered for VAT" in n for n in v["notes"])

    pay = f"/client-invoices/{iid}/payments"
    assert (await boss.call("POST", pay, {"paid_on": str(today()), "amount_minor": 260001})).status_code == 422
    assert (await boss.call("POST", pay, {"paid_on": str(today() + timedelta(days=1))})).status_code == 422
    assert (await boss.post(pay, {"paid_on": str(today()), "amount_minor": 100000, "how": "cash"}))["status"] == "issued"
    assert (await boss.get(f"/organisations/{org}/sales"))["items"][0]["status"] == "part_paid"
    assert ["Left to pay", "R1,600.00"] in (await boss.get(f"/client-invoices/{iid}"))["paper"]["after"]
    assert (await boss.post(pay, {"paid_on": str(today()), "thank": True}))["status"] == "paid"
    assert [m["template"] for m in await mails(iid)] == ["client_invoice", "client_paid"]
    assert (await boss.call("POST", pay, {"paid_on": str(today())})).status_code == 409
    d = await boss.get(f"/client-invoices/{iid}")
    assert d["paper"]["stamp"] == "Paid" and d["paper"]["pay"] is None and len(d["payments"]) == 2
    await boss.delete(f"{pay}/{d['payments'][0]['id']}")
    assert (await row(iid))["status"] == "issued" and (await row(iid))["paid_minor"] == 160000
    s = (await boss.get(f"/organisations/{org}/sales"))["sums"]
    assert s == [{"currency": "ZAR", "open_minor": 100000, "overdue_minor": 0, "paid_minor": 160000}]


async def test_each_merchant_has_its_own_numbers_without_gaps():
    a, org_a, client_a = await merchant()
    b, org_b, client_b = await merchant(prefix="shop")
    one, gone, two = [await draft(a, org_a, client_a) for _ in range(3)]
    zero = await draft(a, org_a, client_a, item(0))
    numbers = [(await a.post(f"/client-invoices/{one}/send"))["number"]]
    assert (await a.call("POST", f"/client-invoices/{zero}/send", {})).status_code == 409
    await a.delete(f"/client-invoices/{gone}")
    numbers.append((await a.post(f"/client-invoices/{two}/send"))["number"])
    assert numbers == ["INV-00001", "INV-00002"]
    assert (await b.post(f"/client-invoices/{await draft(b, org_b, client_b)}/send"))["number"] == "SHOP-00001"


async def test_a_sent_invoice_never_changes():
    boss, org, client = await merchant()
    iid = await draft(boss, org, client)
    await boss.post(f"/client-invoices/{iid}/send")
    assert (await boss.call("PUT", f"/client-invoices/{iid}", {"client_id": client, "lines": [item(1)]})).status_code == 409 and (await boss.call("DELETE", f"/client-invoices/{iid}")).status_code == 409
    for change in ("update sales_invoices set total_minor = 1 where id = %(i)s returning 1", "update sales_invoices set seller = '{}' where id = %(i)s returning 1", "delete from sales_invoices where id = %(i)s returning 1"):
        with pytest.raises(psycopg.errors.CheckViolation):
            await sql(change, i=iid)
    await boss.put(f"/organisations/{org}/sales/details", {**DETAILS, "address": "9 New Street\nPretoria"})
    await boss.put(f"/organisations/{org}/sales/clients/{client}", {"name": "Another Name"})
    v = (await boss.get(f"/client-invoices/{iid}"))["paper"]
    assert v["buyer"]["name"] == "Bright School" and "1 Test Road" in " ".join(v["seller"]["lines"])
    await boss.delete(f"/organisations/{org}/sales/clients/{client}")
    assert (await boss.get(f"/client-invoices/{iid}"))["paper"]["buyer"]["name"] == "Bright School"


async def test_south_african_vat_rules():
    boss, org, client = await merchant(**VAT)
    url = f"/organisations/{org}/sales"
    for bad in ({"vat_number": None}, {"vat_number": "123"}, {"vat_number": "5000000000"}):
        assert (await boss.call("PUT", f"{url}/details", {**DETAILS, **VAT, **bad})).status_code == 422
    v = (await boss.get(f"/client-invoices/{await draft(boss, org, client)}"))["paper"]
    assert v["title"] == "Tax invoice" and ["VAT at 15%", "R15.00"] in v["totals"] and v["total"][1] == "R115.00"
    nowhere = (await boss.post(f"{url}/clients", {"name": "No Address", "email": "no@example.com"}))["id"]
    big = await draft(boss, org, nowhere, item(500000))
    assert "address" in (await boss.get(f"/client-invoices/{big}"))["blockers"][0]
    dollars = await draft(boss, org, client, currency="USD")
    assert "rand" in (await boss.call("POST", f"/client-invoices/{dollars}/send", {})).json()["error"]["message"]
    export = await draft(boss, org, client, item(10000, vat="zero"), currency="USD")
    await boss.post(f"/client-invoices/{export}/send")
    assert (await row(export))["vat_minor"] == 0


async def test_a_credit_note_corrects_it():
    boss, org, client = await merchant(**VAT)
    iid = await draft(boss, org, client, item(9999), item(5000, vat="zero"))
    await boss.post(f"/client-invoices/{iid}/send")
    url = f"/client-invoices/{iid}"
    assert (await boss.call("POST", f"{url}/credit", {"amount_minor": 99999, "reason": "Too much"})).status_code == 409
    part = await boss.post(f"{url}/credit", {"amount_minor": 3333, "reason": "One came back broken"})
    assert part["number"] == "INV-CN-00001"
    await boss.post(f"{url}/payments", {"paid_on": str(today())})
    rest = await boss.post(f"{url}/credit", {"reason": "The order was cancelled"})
    a, b, i = await row(part["id"]), await row(rest["id"]), await row(iid)
    assert a["vat_minor"] + b["vat_minor"] == i["vat_minor"] and a["total_minor"] + b["total_minor"] == i["total_minor"] == i["credited_minor"] and i["status"] == "credited"
    assert (await boss.get(f"/client-invoices/{part['id']}"))["paper"]["title"] == "Credit note"
    assert (await boss.call("POST", f"{url}/send", {})).status_code == 409


async def test_an_unchecked_business_downloads_but_we_do_not_email():
    boss, org, client = await merchant(checked=False)
    iid = await draft(boss, org, client)
    r = await boss.call("POST", f"/client-invoices/{iid}/send", {})
    assert r.status_code == 409 and "company check" in r.json()["error"]["message"] and (await row(iid))["number"] is None
    await boss.post(f"/client-invoices/{iid}/send", {"email": False})
    assert not await mails(iid) and (await boss.call("GET", f"/client-invoices/{iid}/pdf")).content.startswith(b"%PDF-")
    assert (await boss.call("POST", f"/client-invoices/{iid}/remind", {})).status_code == 409


async def test_emails_carry_the_checked_name_and_have_a_daily_limit(monkeypatch):
    boss, org, client = await merchant(legal_name="Some Other Bank Ltd")
    name = (await sql("select name from organisations where id = %(o)s", o=org))[0]["name"]
    iid = await draft(boss, org, client)
    await boss.post(f"/client-invoices/{iid}/send")
    [m] = await mails(iid)
    assert m["from_name"] == name and "Some Other Bank" not in m["subject"] + m["body_text"]
    v = (await boss.get(f"/client-invoices/{iid}"))["paper"]
    assert v["brand"]["name"] == name and f"Trading as {name}" in v["seller"]["lines"]
    monkeypatch.setattr(sales, "EMAILS_A_DAY", 1)
    assert "in one day" in (await boss.call("POST", f"/client-invoices/{iid}/send", {})).json()["error"]["message"]


async def test_reminders_are_not_a_flood():
    boss, org, client = await merchant()
    iid = await draft(boss, org, client)
    assert (await boss.call("POST", f"/client-invoices/{iid}/remind", {})).status_code == 409
    await boss.post(f"/client-invoices/{iid}/send")
    await boss.post(f"/client-invoices/{iid}/remind")
    assert (await boss.call("POST", f"/client-invoices/{iid}/remind", {})).json()["error"]["code"] == "too_soon"


async def test_a_client_on_afrivexis_needs_an_agreed_job():
    boss, org, client = await merchant()
    buyer, other, job = await agreed_job(boss, org)
    body = {"client_id": client, "project_id": job, "lines": [item(10000)]}
    assert (await boss.call("POST", f"/organisations/{org}/sales", body)).status_code == 422  # a job that only one side recorded connects to nobody
    await sql("update projects set status = 'planned', starts_at = now(), due_at = %(d)s, rules_accepted_at = now() where id = %(p)s returning 1", p=job, d=soon(20))
    assert (await boss.get(f"/organisations/{org}/sales/jobs"))[0]["on_afrivexis"]
    iid = await draft(boss, org, client, project_id=job)
    assert (await buyer.call("GET", f"/client-invoices/{iid}")).status_code == 404 and not (await buyer.get(f"/organisations/{other}/sales/received"))["items"]
    await boss.post(f"/client-invoices/{iid}/send", {"email": False})
    [got] = (await buyer.get(f"/organisations/{other}/sales/received"))["items"]
    seen = await buyer.get(f"/client-invoices/{got['id']}")
    assert not seen["own"] and "row" not in seen and "payments" not in seen
    assert (await buyer.call("GET", f"/client-invoices/{iid}/pdf")).status_code == 200
    for step in ("send", "remind", "credit", "payments"):
        assert (await buyer.call("POST", f"/client-invoices/{iid}/{step}", {"reason": "Not mine", "paid_on": str(today())} if step in ("credit", "payments") else {})).status_code in (404, 422)
    assert (await buyer.call("POST", "/reports", {"target_type": "client_invoice", "target_id": iid, "reason": "scam"})).status_code == 201
    assert str((await sql("select organisation_id from user_reports where target_id = %(i)s", i=iid))[0]["organisation_id"]) == org


async def test_nobody_else_reads_them_and_staff_only_with_the_owners_yes():
    boss, org, client = await merchant()
    iid = await draft(boss, org, client)
    await boss.post(f"/client-invoices/{iid}/send")
    stranger = await sign_up()
    mine = await organisation(stranger)
    admin, helper = await staff("super_admin"), await staff("support")
    for who in (stranger, admin, helper):
        for path in (f"/client-invoices/{iid}", f"/client-invoices/{iid}/pdf", f"/organisations/{org}/sales", f"/organisations/{org}/sales/details", f"/organisations/{org}/sales/clients", f"/organisations/{org}/sales/export?year={today().year}"):
            assert (await who.call("GET", path)).status_code == 404, path
    assert (await stranger.call("POST", f"/organisations/{mine}/sales", {"client_id": client, "lines": [item(1)]})).status_code == 422  # another merchant's client
    assert (await helper.call("GET", f"/admin/organisations/{org}/records")).status_code == 403
    ask = await helper.post(f"/admin/organisations/{org}/support-access", {"reason": "They asked for help with an invoice"})
    await boss.post(f"/organisations/{org}/support-access/{ask['id']}", {"approve": True})
    assert (await helper.get(f"/admin/organisations/{org}/records"))["client_invoices"][0]["number"] == "INV-00001"


async def test_roles_and_bank_details():
    boss, org, client = await merchant()
    seller, books, buyer = await member(boss, org, "sales"), await member(boss, org, "finance"), await member(boss, org, "procurement")
    url = f"/organisations/{org}/sales"
    assert (await seller.call("GET", url)).status_code == 200 and (await buyer.call("GET", url)).status_code == 403
    await draft(seller, org, client)
    assert (await seller.call("PUT", f"{url}/details", DETAILS)).status_code == 403
    books.ago = 86400
    assert (await books.call("PUT", f"{url}/details", {**DETAILS, "phone": "012 000 0000"})).status_code == 200
    assert (await books.call("PUT", f"{url}/details", {**DETAILS, "bank_account_number": "99999999"})).json()["error"]["code"] == "confirm_sign_in"
    books.ago = 0
    await books.put(f"{url}/details", {**DETAILS, "bank_account_number": "99999999"})
    assert await sql("select 1 from notifications where user_id = %(u)s and title like 'The bank details%%'", u=boss.id)
    logged = await sql("select changes from audit_logs where organisation_id = %(o)s and action = 'sales.details_changed'", o=org)
    assert "99999999" not in str(logged)
    assert (await books.call("PUT", f"{url}/details", {**DETAILS, "bank_name": None})).status_code == 422
    await books.put(f"{url}/details", {**DETAILS, **dict.fromkeys(BANK), "other_payment": "Cash on delivery"})


async def test_the_bookkeepers_file_is_safe_to_open():
    boss, org, _ = await merchant(**VAT)
    client = (await boss.post(f"/organisations/{org}/sales/clients", {"name": "=HYPERLINK(1)", "email": "x@example.com"}))["id"]
    iid = await draft(boss, org, client)
    await boss.post(f"/client-invoices/{iid}/send")
    await boss.post(f"/client-invoices/{iid}/credit", {"reason": "Wrong client"})
    r = await boss.call("GET", f"/organisations/{org}/sales/export?year={today().year}")
    lines = r.text.splitlines()
    assert "'=HYPERLINK(1)" in lines[1] and "100.00,15.00,115.00" in lines[1] and "-100.00,-15.00,-115.00" in lines[2]


async def test_closing_an_organisation_keeps_only_the_clients_copy():
    boss, org, client = await merchant()
    _, other, job = await agreed_job(boss, org)
    await sql("update projects set status = 'planned', starts_at = now(), due_at = %(d)s, rules_accepted_at = now() where id = %(p)s returning 1", p=job, d=soon(20))
    kept, gone, unsent = await draft(boss, org, client, project_id=job), await draft(boss, org, client), await draft(boss, org, client, project_id=job)
    for i in (kept, gone):
        await boss.post(f"/client-invoices/{i}/send")
        await boss.post(f"/client-invoices/{i}/payments", {"paid_on": str(today())})
    await sql("update organisations set status = 'closing', close_after = now() - interval '1 day' where id = %(o)s returning 1", o=org)
    await jobs.privacy()
    left = await sql("select id from sales_invoices where organisation_id = %(o)s", o=org)
    assert [str(r["id"]) for r in left] == [kept] and unsent and not await sql("select 1 from sales_details where organisation_id = %(o)s", o=org) and not await sql("select 1 from sales_clients where organisation_id = %(o)s", o=org)

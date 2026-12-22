import hashlib
import hmac
import json
from uuid import uuid4

import httpx
import pytest

from app import jobs, notify, whatsapp
from app.config import settings
from app.db import transaction
from app.scam import signs

from .conftest import listing, member, organisation, sign_up, soon, sql, staff
from .test_business import published


async def sector_id(code: str) -> str:
    return str((await sql("select id from sectors where code = %(c)s", c=code))[0]["id"])


@pytest.mark.parametrize(("text", "codes"), [
    ("Pay R1 500 to release your tender award", ["upfront_fee"]), ("There is a tender processing fee of R300", ["upfront_fee"]), ("Funding guaranteed in 24 hours", ["guaranteed"]),
    ("Please send your OTP to confirm", ["secrets"]), ("We never charge a fee to award a tender", []), ("Payment within 30 days of invoice", []), ("The deposit is refunded after delivery", []),
    ("Send your quotation before Friday", []), ("Please pay a small registration fee of R200 first", ["upfront_fee"]), ("Pay the balance in bitcoin", ["hard_to_trace"])])
def test_scam_signs(text, codes):
    assert [s["code"] for s in signs(text)] == codes


async def test_scam_report_reaches_staff_who_can_show_a_caution(anon):
    bad, victim, mod = await sign_up(), await sign_up(), await staff("moderator")
    org = await published(bad, name="Quick Tenders")
    await bad.patch(f"/organisations/{org}/company", {"description": "Pay a fee to get your tender award"})
    slug = (await anon.get("/companies?q=Quick"))["items"][0]["slug"]
    page = await anon.get(f"/companies/{slug}")
    assert page["warnings"][0]["code"] == "upfront_fee" and page["caution"] is None
    await victim.post("/reports", {"target_type": "company", "target_id": org, "reason": "scam", "details": "They asked me for money"})
    assert any("scam report" in n["title"] for n in (await mod.get("/me/notifications"))["items"])
    q = await mod.get("/desk/safety")
    row = next(o for o in q["organisations"] if o["id"] == org)
    assert row["open_reports"] == 1 and row["signals"] == {"upfront_fee": 1}
    assert (await victim.call("GET", "/desk/safety")).status_code == 404
    await mod.put(f"/desk/safety/organisations/{org}/caution", {"note": "We are checking reports about this company", "reason": "Scam report"})
    assert (await anon.get(f"/companies/{slug}"))["caution"]["note"].startswith("We are checking")
    assert (await bad.call("PATCH", f"/organisations/{org}", {"caution_note": None})).status_code == 422


async def test_message_warning_is_shown_and_its_words_are_not_kept():
    a, b = await sign_up(), await sign_up()
    oa, ob = await published(a), await published(b)
    x = await a.post("/connections", {"from_org": oa, "to_org": ob, "kind": "introduction", "purpose": "We would like to work together"})
    conv = (await b.post(f"/connections/{x['id']}/answer", {"answer": "accepted"}))["conversation_id"]
    await a.post(f"/conversations/{conv}/messages", {"body": "Send me your banking pin and password today"})
    assert (await b.get(f"/conversations/{conv}"))["messages"][-1]["warnings"][0]["code"] == "secrets"
    assert (await a.get(f"/conversations/{conv}"))["messages"][-1]["warnings"] == []
    assert "banking" not in str(await sql("select * from safety_signals"))


async def test_readiness_is_judged_on_the_closing_day():
    p = await sign_up()
    org = await organisation(p)
    r, v = await staff("researcher"), await staff("reviewer")
    oid = await listing(r, v, closes_at=soon(40), requirements=[{"kind": "document", "description": "Valid COIDA letter of good standing", "mandatory": True}])
    day = (await sql("select current_date + 20 as a, current_date + 200 as b"))[0]
    await p.post(f"/organisations/{org}/compliance", {"kind": "tax_status", "name": "Tax PIN", "valid_until": str(day["a"])})
    await p.post(f"/organisations/{org}/compliance", {"kind": "csd", "name": "CSD", "valid_until": str(day["b"])})
    d = await p.get(f"/organisations/{org}/readiness?opportunity_id={oid}")
    s = {i["kind"]: i for i in d["items"]}
    assert s["tax_status"]["state"] == "expires_first" and s["csd"]["state"] == "ready" and s["company_registration"]["state"] == "missing" and s["bid_forms"]["state"] == "each_bid"
    assert s["coida"]["asked_for"] and "cidb" not in s and (d["ready"], d["of"]) == (1, 4)
    assert {i["kind"]: i["state"] for i in (await p.get(f"/organisations/{org}/readiness"))["items"]}["tax_status"] == "expiring"
    assert (await (await sign_up()).call("GET", f"/organisations/{org}/readiness")).status_code == 404
    boss = await staff("content_editor")
    item = (await boss.get("/desk/readiness"))[0]
    body = {k: item[k] for k in ("country_code", "kind", "title", "guidance", "official_url", "needed", "sector_id", "per_bid", "active", "sort")}
    await boss.put(f"/desk/readiness/{item['id']}", {**body, "checked_today": True})
    assert (await boss.get("/desk/readiness"))[0]["checked_on"]


async def test_manufacturers_and_carriers_are_easy_to_find(anon):
    p = await sign_up()
    org = await published(p, name="Cold Road Carriers")
    good = {"cold_storage": True, "fleet_size": 12, "vehicle_types": ["Refrigerated truck"], "routes": "Durban to Lusaka"}
    assert (await p.call("PATCH", f"/organisations/{org}/company", {"sector_details": good})).status_code == 422
    freight = (await sql("select id from sectors where code = 'freight'"))[0]["id"]
    await p.patch(f"/organisations/{org}/company", {"sectors": [str(freight)], "sector_details": good})
    assert (await p.call("PATCH", f"/organisations/{org}/company", {"sector_details": {"vehicle_types": ["Rocket"]}})).status_code == 422

    async def found(q):
        return [c["name"] for c in (await anon.get(f"/companies?{q}"))["items"]]
    assert await found("detail=cold_storage:yes&detail=fleet_size:10&detail=vehicle_types:Refrigerated truck") == ["Cold Road Carriers"]
    assert await found("detail=fleet_size:20") == [] and await found("detail=fleet_size:-15") == ["Cold Road Carriers"]
    for bad in ("nope:1", "routes:x", "fleet_size:NaN", "fleet_size:x"):
        assert (await anon.call("GET", f"/companies?detail={bad}")).status_code == 422
    page = await anon.get("/sectors/logistics")
    assert page["companies"]["total"] >= 1 and any(f["key"] == "cold_storage" for f in page["fields"]) and page["intro"]
    assert {"id", "featured", "intro"} <= set((await anon.get("/meta"))["sectors"][0])
    boss = await staff("super_admin")
    f = await boss.post("/admin/sector-fields", {"sector_id": await sector_id("tourism"), "key": f"rooms_{uuid4().hex[:8]}", "label": "Rooms", "kind": "number", "filterable": True})
    await boss.put(f"/admin/sector-fields/{f['id']}", {"label": "Rooms", "active": False})
    assert (await p.call("POST", "/admin/sector-fields", {"sector_id": await sector_id("tourism"), "key": "abc", "label": "x", "kind": "text"})).status_code == 404


async def test_goods_and_delivery_together():
    buyer = await sign_up()
    org = await published(buyer)
    body = {"title": "Desks", "description": "School desks", "country_code": "ZA", "currency": "ZAR", "closes_at": soon(3), "delivery": "separate_transport", "collect_from": "Durban", "delivery_location": "Polokwane", "items": [{"description": "Desk", "quantity": 40}]}
    rid = (await buyer.post(f"/organisations/{org}/rfqs", body))["id"]
    t = await buyer.post(f"/rfqs/{rid}/transport")
    assert (await buyer.post(f"/rfqs/{rid}/transport"))["id"] == t["id"]
    new = await buyer.get(f"/rfqs/{t['id']}")
    assert new["status"] == "draft" and "Durban" in new["description"] and new["items"][0]["description"] == "Desk" and new["goods_request"]["id"] == rid
    assert (await buyer.get(f"/rfqs/{rid}"))["transport_request"]["id"] == t["id"]
    assert (await (await sign_up()).call("POST", f"/rfqs/{rid}/transport")).status_code == 404


async def test_results_stay_private_until_shared(anon):
    p, checker = await sign_up(), await staff("reviewer")
    org = await organisation(p)
    reader = await member(p, org, "readonly")
    base = {"kind": "contract_won", "happened_on": "2026-11-01", "title": "School desks", "helped": "yes", "count_publicly": True}
    assert (await p.call("POST", f"/organisations/{org}/results", {**base, "amount": 500})).status_code == 422
    assert (await p.call("POST", f"/organisations/{org}/results", {**base, "happened_on": "2099-01-01"})).status_code == 422
    assert (await reader.call("POST", f"/organisations/{org}/results", base)).status_code == 403
    r = (await p.post(f"/organisations/{org}/results", {**base, "amount": "50000.00", "currency": "ZAR"}))["id"]
    assert (await checker.get("/desk/results"))["total"] == 0
    assert (await (await sign_up()).call("DELETE", f"/results/{r}")).status_code == 404
    await p.post(f"/results/{r}/check", {"evidence": "Order number 123, contact the buyer"})
    await checker.post(f"/desk/results/{r}", {"confirmed": True, "note": "Buyer confirmed the order"})
    assert (await p.get(f"/organisations/{org}/results"))[0]["check_status"] == "confirmed"

    def won(d):
        return next(k for k in d["results"] if k["kind"] == "contract_won")
    s = won(await anon.get("/results/summary?period_start=2026-01-01"))
    assert s["confirmed"]["small"] and s["confirmed"]["money"] == [] and s["reported"]["results"] == 0
    for _ in range(4):
        q = await sign_up()
        o = await organisation(q)
        x = (await q.post(f"/organisations/{o}/results", {**base, "amount": "10.00", "currency": "ZAR"}))["id"]
        await q.post(f"/results/{x}/check", {"evidence": "Order attached to email"})
        await checker.post(f"/desk/results/{x}", {"confirmed": True, "note": "Checked it"})
    s = won(await anon.get("/results/summary?period_start=2026-01-01"))
    assert s["confirmed"]["results"] == 5 and float(s["confirmed"]["money"][0]["total"]) == 50040


async def test_languages_can_be_corrected_without_a_release(anon):
    ed, rev, p = await staff("content_editor"), await staff("reviewer"), await sign_up()
    await ed.put("/desk/languages/zu/strings", {"strings": {"nav.home": "Ikhaya"}})
    d = await anon.get("/languages/zu")
    assert d["strings"] == {"nav.home": "Ikhaya"} and d["status"] == "draft"
    assert (await ed.call("PUT", "/desk/languages/zu", {"status": "checked", "note": "Read by a fluent speaker"})).status_code == 403
    await rev.put("/desk/languages/zu", {"status": "checked", "note": "Read by a fluent speaker"})
    assert next(x for x in await anon.get("/languages") if x["code"] == "zu")["checked_on"]
    assert (await p.patch("/me", {"ui_language": "zu", "low_data": True}))["profile"]["low_data"] is True
    assert (await p.call("PATCH", "/me", {"ui_language": "xx"})).status_code == 422
    await ed.put("/desk/languages/zu/strings", {"strings": {"nav.home": None}})
    await rev.put("/desk/languages/zu", {"status": "draft", "note": "Back to draft"})


async def test_staff_can_preview_a_feature_that_is_off(anon):
    boss, p = await staff("super_admin"), await sign_up()
    await boss.put("/admin/flags/results", {"enabled": False, "staff_preview": True, "reason": "Trying it first"})
    try:
        assert (await anon.call("GET", "/results/summary")).status_code == 404 and (await p.call("GET", "/results/summary")).status_code == 404
        assert (await boss.get("/meta"))["features"]["results"] and not (await anon.get("/meta"))["features"]["results"]
        await boss.get("/results/summary")
        assert (await boss.call("PUT", "/admin/flags/whatsapp", {"enabled": True, "reason": "Turn it on"})).json()["error"]["code"] == "not_set_up"
    finally:
        await boss.put("/admin/flags/results", {"enabled": True, "reason": "Back on"})


async def test_whatsapp_from_linking_to_stop(anon, monkeypatch):
    for k, v in {"token": "t", "phone_id": "55", "number": "27110000000", "app_secret": "s3", "verify_token": "vt", "api_version": "v1.0"}.items():
        monkeypatch.setattr(settings(), f"whatsapp_{k}", v)
    sent = []

    async def post(_client, body):
        sent.append(body)
        return f"wamid.{len(sent)}"
    monkeypatch.setattr(whatsapp, "post", post)

    async def event(value, secret=b"s3"):
        raw = json.dumps({"entry": [{"changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "55"}, **value}}]}]}).encode()
        return await anon.http.post("/webhooks/whatsapp", content=raw, headers={"x-hub-signature-256": "sha256=" + hmac.new(secret, raw, hashlib.sha256).hexdigest()})

    async def says(mid, text, phone="27820000001"):
        return await event({"messages": [{"id": mid, "from": phone, "type": "text", "text": {"body": text}}]})
    await sql("update feature_flags set enabled = true where key = 'whatsapp' returning key")
    try:
        assert (await anon.http.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=vt&hub.challenge=42")).text == "42"
        assert (await anon.http.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=no&hub.challenge=42")).status_code == 403
        p = await sign_up()
        code = (await p.post("/me/whatsapp/link"))["message"]
        assert (await event({"messages": [{"id": "x", "from": "1", "text": {"body": code}}]}, b"wrong")).status_code == 401
        assert (await says("a1", code)).status_code == 200
        me = await p.get("/me/whatsapp")
        assert me["linked"] and me["phone"] == "…0001" and "linked" in sent[-1]["text"]["body"]
        assert "expired" in (await says("a2", code), sent[-1]["text"]["body"])[1]

        async def tell(n):
            async with transaction() as db:
                await notify.notify(db, p.id, "matches", f"New tender\n{n}", "", "/opportunities/1")
            await jobs.JOBS["whatsapp"][1]()
        await tell(0)
        assert not any(b["type"] == "template" for b in sent)  # nothing until the person ticks it
        await p.put("/me/preferences", {"categories": [{"category": "matches", "in_app": True, "email": False, "whatsapp": True}]})
        for n in range(5):
            await tell(n)
        out = [b for b in sent if b["type"] == "template"]
        assert len(out) == 3 and out[0]["template"]["components"][0]["parameters"][0]["text"] == "New tender 0"
        pid = (await sql("select provider_id from whatsapp_outbox where user_id = %(u)s and status = 'sent' order by sent_at limit 1", u=p.id))[0]["provider_id"]
        await event({"statuses": [{"id": pid, "status": "read"}]})
        await event({"statuses": [{"id": pid, "status": "delivered"}]})
        assert (await sql("select status from whatsapp_outbox where provider_id = %(p)s", p=pid))[0]["status"] == "read"
        await says("a3", "STOP")
        assert (await p.get("/me/whatsapp"))["paused"]
        await p.delete("/me/whatsapp")
        assert not (await p.get("/me/whatsapp"))["linked"]
    finally:
        await sql("update feature_flags set enabled = false where key = 'whatsapp' returning key")


async def test_whatsapp_failure_is_kept_without_the_token(monkeypatch):
    for k in ("token", "phone_id", "number", "app_secret", "verify_token", "api_version"):
        monkeypatch.setattr(settings(), f"whatsapp_{k}", "secret-value")
    p = await sign_up()
    await p.get("/me")
    await sql("insert into whatsapp_links (user_id, phone, linked_at) values (%(u)s, '27829999999', now()) returning phone", u=p.id)
    await sql("insert into whatsapp_outbox (user_id, category, title, path) values (%(u)s, 'matches', 't', '/x') returning id", u=p.id)
    await sql("update feature_flags set enabled = true where key = 'whatsapp' returning key")

    async def fail(*_):
        r = httpx.Response(400, request=httpx.Request("POST", "https://example.org/secret-value"))
        r.raise_for_status()
    monkeypatch.setattr(whatsapp, "post", fail)
    try:
        await whatsapp.send_due()
        row = (await sql("select status, last_error from whatsapp_outbox where user_id = %(u)s", u=p.id))[0]
        assert row == {"status": "failed", "last_error": "HTTPStatusError 400"}
    finally:
        await sql("update feature_flags set enabled = false where key = 'whatsapp' returning key")

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from app import jobs
from app.importers import etenders, run_import
from app.importers.country_figures import parse
from app.matching import score

from .conftest import listing, organisation, sign_up, soon, source, sql, staff


async def test_listing_needs_a_second_person_and_a_checked_source(anon):
    r, v = await staff("researcher"), await staff("reviewer")
    oid = await listing(r)
    assert (await anon.call("GET", f"/opportunities/{oid}")).status_code == 404
    ok = {"status": "verified_active", "note": "Checked it all", "source_opened": True, "dates_checked": True}
    assert (await r.call("POST", f"/research/opportunities/{oid}/status", ok)).status_code == 403
    assert (await v.call("POST", f"/research/opportunities/{oid}/status", {**ok, "source_opened": False})).status_code in (409, 422)
    await v.post(f"/research/opportunities/{oid}/status", ok)
    o = await anon.get(f"/opportunities/{oid}")
    assert o["status"] == "verified_active" and o["source_url"] == "https://example.org/notice"
    own = await listing(v)
    assert (await v.call("POST", f"/research/opportunities/{own}/status", ok)).status_code == 403


async def test_expired_listings_are_never_open(anon):
    r, v = await staff("researcher"), await staff("reviewer")
    oid = await listing(r, v, title="Expiring soon tender zebra")
    assert (await anon.get("/opportunities?q=zebra"))["total"] == 1
    await sql("update opportunities set closes_at = now() - interval '1 minute' where id = %(i)s returning id", i=oid)
    assert (await anon.get("/opportunities?q=zebra"))["total"] == 0      # before the job has run
    assert (await anon.get(f"/opportunities/{oid}"))["status"] == "closed"
    await jobs.close_expired()
    assert (await sql("select status from opportunities where id = %(i)s", i=oid))[0]["status"] == "closed"


async def test_filters(anon):
    r, v = await staff("researcher"), await staff("reviewer")
    await listing(r, v, category="work", type="internship", title="Junior welder place giraffe", pay="paid", for_groups=["youth"])
    assert (await anon.get("/opportunities?q=giraffe&group=youth&pay=paid&category=work&country=ZA"))["total"] == 1
    assert (await anon.get("/opportunities?q=giraffe&group=women"))["total"] == 0
    assert (await anon.get("/opportunities?q=" + "%27%3B drop table app.users --"))["total"] == 0


async def test_saved_search_sends_one_alert_and_reminders_do_not_repeat():
    r, v, p = await staff("researcher"), await staff("reviewer"), await sign_up()
    await p.post("/opportunities/searches", {"name": "Pumps", "filters": {"q": "okapi"}, "frequency": "instant"})
    oid = await listing(r, v, title="Supply of okapi pumps", closes_at=soon(1.5))
    await jobs.alerts()
    await jobs.alerts()
    await p.put(f"/opportunities/{oid}/save", {"remind": True})
    await jobs.reminders()
    await jobs.reminders()
    got = [n["category"] for n in (await p.get("/me/notifications"))["items"]]
    assert sorted(got) == ["deadlines", "matches"]
    assert len(await sql("select 1 from email_outbox where user_id = %(u)s", u=p.id)) == 2
    for i in range(2):
        await p.post("/opportunities/searches", {"name": f"s{i}", "filters": {}, "frequency": "daily"})
    assert (await p.call("POST", "/opportunities/searches", {"name": "x", "filters": {}, "frequency": "daily"})).status_code == 402


async def test_team_notes_stay_in_the_team():
    r, v, a, b = await staff("researcher"), await staff("reviewer"), await sign_up(), await sign_up()
    org, oid = await organisation(a), await listing(r, v)
    await a.put(f"/opportunities/{oid}/save", {"organisation_id": org, "notes": "Our secret price"})
    assert (await b.call("GET", f"/opportunities/saved?org={org}")).status_code == 404
    assert "secret" not in str(await b.get("/opportunities/saved"))


def test_matching_explains_itself():
    c = {"sectors": [{"id": 1, "parent_id": None, "name": "Construction"}], "country_code": "ZA", "operating_countries": [], "region_id": None, "certs": [], "papers": [{"kind": "tax_status", "name": "Tax", "valid_until": datetime.now(UTC).date() - timedelta(1)}],
         "offer_words": {"plumbing"}, "profile_words": set(), "offers": 1, "registration_number": "1", "kind": "registered", "name": "X", "description": "", "tagline": ""}
    o = {"title": "Plumbing repairs", "description": "", "country_code": "ZA", "closes_at": None, "category": "procurement", "value_max": None}
    m = score(c, o, [{"id": 1, "parent_id": None, "name": "Construction"}], [{"description": "Valid tax clearance", "mandatory": True, "kind": "document"}], datetime.now(UTC).date())
    assert m["score"] >= 60 and any("tax" in x.lower() for x in m["missing"]) and any("Construction" in x for x in m["matched"])


def test_a_notice_in_another_language_reaches_who_sells_it():
    c = {"sectors": [], "country_code": "SN", "operating_countries": [], "region_id": None, "certs": [], "papers": [], "offer_words": {"fertiliser"}, "same": {"engrais": "fertiliser", "plant food": "fertiliser", "pompe solaire": "solar pump"},
         "profile_words": set(), "offers": 1, "registration_number": "1", "kind": "registered", "name": "X", "description": "", "tagline": ""}
    today = datetime.now(UTC).date()
    said = lambda title: next((x for x in score({**c, "offer_words": {"npk"}}, {"title": title, "description": "", "country_code": "SN"}, [], [], today)["matched"] if "mention" in x), None)  # noqa: E731
    assert said("Fourniture d'engrais") == "Your products or description mention: fertiliser" and "solar pump" in said("Une pompe solaire")
    assert said("Fourniture de papier") is None


FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "etenders.json").read_text())


async def test_import_keeps_the_source_and_never_verifies(monkeypatch, anon):
    pages = {"now": FIXTURE}

    async def fetch(_since):
        for rel in pages["now"]["releases"]:
            yield etenders.parse(rel)
    monkeypatch.setitem(__import__("app.importers", fromlist=["IMPORTERS"]).IMPORTERS, "etenders_ocds", fetch)
    await sql("update data_sources set import_enabled = true where code = 'etenders_za' returning id")
    first = await run_import("etenders_za")
    assert first["created"] == 2 and first["failed"] == 0, first
    o = (await anon.get("/opportunities?q=TEST/2026/01"))["items"][0]
    assert o["status"] == "unverified_lead" and o["source_name"].startswith("eTenders") and o["value_max"] is None
    assert (await run_import("etenders_za"))["unchanged"] == 2
    changed = json.loads(json.dumps(FIXTURE))
    changed["releases"][0]["tender"]["tenderPeriod"]["endDate"] = "2099-02-01T11:00:00Z"
    pages["now"] = changed
    assert (await run_import("etenders_za"))["updated"] == 1
    assert "2099-02-01" in (await anon.get(f"/opportunities/{o['id']}"))["closes_at"]
    async with __import__("app.db", fromlist=["transaction"]).transaction() as db:
        import psycopg
        with pytest.raises(psycopg.errors.CheckViolation):
            await db.run("update opportunities set status = 'verified_active' where id = %(i)s", i=o["id"])


def test_tender_times_are_south_african_and_news_waits_for_a_person():
    rel = json.loads(json.dumps(FIXTURE["releases"][0]))
    rec = etenders.parse(rel)
    assert rec["closes_at"].isoformat() == "2099-01-15T11:00:00+02:00" and not rec["news"]
    assert "/release/" in rec["record_url"] and "/release/" not in rec["source_url"]
    for words in ("Publication of Names of Bidders in Respect of Advertised Bids", "Bids Received Register: Panel", "Notification of award for trench covers", "Validity Extension The provision of bush clearing"):
        rel["tender"]["description"] = words
        assert etenders.parse(rel)["news"], words
    rel["tender"]["description"] = "Supply of theatre linen (multi award bid), feeder line in Nancefield Extension 9"
    assert not etenders.parse(rel)["news"]


async def test_one_broken_tender_does_not_lose_the_page(monkeypatch):
    """The real service answers 500 for any page that holds a notice it can't write."""
    total, broken, down = 150, {3, 70, 71}, False

    def answer(request: httpx.Request) -> httpx.Response:
        page, size = int(request.url.params["PageNumber"]), int(request.url.params["PageSize"])
        want = range((page - 1) * size, min(page * size, total))
        if down or broken & set(want):
            return httpx.Response(500)
        return httpx.Response(200, json={"releases": [{**FIXTURE["releases"][0], "ocid": f"n-{i}"} for i in want]})
    real = httpx.AsyncClient
    monkeypatch.setattr(etenders, "PAUSE", 0)
    monkeypatch.setattr(etenders.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(answer), **k))
    rows = [r async for r in etenders.fetch(None)]
    assert [i for i, r in enumerate(rows) if "error" in r] == sorted(broken) and len(rows) == total
    assert {r["external_id"] for r in rows if "error" not in r} == {f"n-{i}" for i in range(total)} - {f"n-{i}" for i in broken}
    down = True
    with pytest.raises(RuntimeError):
        [r async for r in etenders.fetch(None)]


def test_country_figures_skip_missing_years():
    row = {"indicator": {"id": "SP.POP.TOTL"}, "country": {"id": "ZA"}, "date": "2025", "value": 10}
    assert parse([{}, [row, {**row, "date": "2024", "value": None}]]) == [{"country": "ZA", "code": "SP.POP.TOTL", "year": 2025, "value": 10}]


async def test_reports_reach_the_desk():
    r, v, p = await staff("researcher"), await staff("reviewer"), await sign_up()
    oid = await listing(r, v)
    rep = await p.post("/reports", {"target_type": "opportunity", "target_id": oid, "reason": "outdated", "details": "Closed yesterday"})
    await v.post(f"/research/reports/{rep['id']}", {"status": "corrected", "resolution": "Closing date fixed"})
    assert (await p.get("/reports/mine"))[0]["status"] == "corrected"


async def test_bid_workspace_and_calendar(anon):
    r, v, p = await staff("researcher"), await staff("reviewer"), await sign_up()
    org = await organisation(p)
    paper = await p.post(f"/organisations/{org}/compliance", {"kind": "tax_status", "name": "Tax PIN", "valid_until": (datetime.now(UTC) + timedelta(days=5)).date().isoformat()})
    oid = await listing(r, v, closes_at=soon(3), requirements=[{"kind": "document", "description": "Valid tax status PIN", "mandatory": True}])
    bid = (await p.post(f"/organisations/{org}/bids", {"opportunity_id": oid}))["id"]
    b = await p.get(f"/bids/{bid}")
    must = next(t for t in b["tasks"] if t["mandatory"])
    assert must["compliance_item_id"] == paper["id"] and b["ready"]["compulsory_open"] == 1
    await p.patch(f"/bids/{bid}/tasks/{must['id']}", {"done": True})
    await p.patch(f"/bids/{bid}", {"decision": "go", "decision_answers": {"can_deliver": True}})
    assert (await p.get(f"/bids/{bid}"))["stage"] == "preparing"
    assert (await (await sign_up()).call("GET", f"/bids/{bid}")).status_code == 404
    await jobs.reminders()
    assert any("Tax PIN" in n["title"] for n in (await p.get("/me/notifications"))["items"])
    await p.put(f"/opportunities/{oid}/save", {})
    path = (await p.post("/me/calendar"))["path"]
    cal = await anon.call("GET", path)
    assert "BEGIN:VEVENT" in cal.text and all(len(x.encode()) <= 75 for x in cal.text.split("\r\n"))
    await p.post("/me/calendar")
    assert (await anon.call("GET", path)).status_code == 404


async def test_source_id_is_known():
    assert await source("etenders_za")

"""The register of sources: who confirms, what a refusal closes, and what the public sees."""
import uuid
from datetime import date

from .conftest import sign_up, sql, staff

GOOD = {"decision": "confirmed", "official": True, "terms_read": True, "compared": True, "evidence_url": "https://example.org/about", "months": 6, "note": "The ministry links to it."}


async def add(who, **more):
    name = f"test_{uuid.uuid4().hex[:8]}"
    host = f"{name.replace('_', '-')}.example.org"
    body = {"code": name, "name": f"Source {name}", "authority_type": "government", "country_code": "KE", "url": f"https://www.{host}/tenders", "permission_status": "allowed", **more}
    return (await who.post("/research/sources", body))["id"], host


async def test_two_people_confirm_a_source_and_a_change_asks_again(anon):
    researcher, reviewer = await staff("researcher"), await staff("reviewer")
    sid, host = await add(researcher)
    url = f"/research/register/{sid}/decide"
    assert (await researcher.call("POST", url, GOOD)).status_code == 403
    own, _ = await add(reviewer)
    assert (await reviewer.call("POST", f"/research/register/{own}/decide", GOOD)).status_code == 403
    for missing in ({"official": False}, {"terms_read": False}, {"compared": False}):
        assert (await reviewer.call("POST", url, {**GOOD, **missing})).status_code == 409
    assert (await reviewer.call("POST", url, {**GOOD, "evidence_url": None})).status_code == 422
    name = f"Source test_{host.split('.')[0].removeprefix('test-')}"
    assert name not in {s["name"] for s in await anon.get("/sources")}
    await reviewer.post(url, GOOD)
    s = next(x for x in (await reviewer.get("/research/register"))["sources"] if x["id"] == sid)
    assert s["state"] == "confirmed" and s["sites"] == [host] and s["confirmed_by"] and s["confirm_again_on"]
    public = next(x for x in await anon.get("/sources") if x["name"] == name)
    assert "confirmed_by" not in public and "notes" not in public
    await researcher.post(f"/research/register/{sid}/sites", {"host": f"data.{host}"})
    s = next(x for x in (await reviewer.get("/research/register"))["sources"] if x["id"] == sid)
    assert s["state"] == "waiting" and [c["decision"] for c in await reviewer.get(f"/research/register/{sid}/checks")] == ["waiting", "confirmed"]


async def test_an_owner_who_works_alone_can_confirm_and_the_record_says_so():
    boss = await staff("super_admin")
    sid, _ = await add(boss)
    assert (await boss.call("POST", f"/research/register/{sid}/decide", GOOD)).status_code in (200, 403)
    others = await sql("update staff_roles set ended_at = now() where ended_at is null and user_id <> %(u)s returning id", u=boss.id)
    try:
        await boss.post(f"/research/register/{sid}/decide", GOOD)
        assert "same person" in (await boss.get(f"/research/register/{sid}/checks"))[0]["note"]
    finally:
        if others:
            await sql("update staff_roles set ended_at = null where id = any(%(i)s) and role_code <> 'super_admin' returning id", i=[r["id"] for r in others])


async def test_terms_come_first_and_an_import_needs_a_confirmed_source():
    researcher, reviewer = await staff("researcher"), await staff("reviewer")
    sid, _ = await add(researcher, permission_status="to_review")
    r = await reviewer.call("POST", f"/research/register/{sid}/decide", GOOD)
    assert r.status_code == 409 and r.json()["error"]["code"] == "terms_missing"
    await sql("update data_sources set import_enabled = false where code = 'etenders_za' returning id")
    za = next(s for s in await researcher.get("/research/sources") if s["code"] == "etenders_za")
    body = {k: za[k] for k in ("code", "name", "authority_type", "country_code", "url", "licence", "permission_status")}
    r = await researcher.call("PUT", f"/research/sources/{za['id']}", {**body, "access_method": "api", "import_enabled": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_confirmed"


async def headline(writer, host):
    return (await writer.post("/desk/feed/headlines", {"title": "A new road opens in the north", "source_name": "Example", "url": f"https://news.{host}/{uuid.uuid4().hex}", "why": "Trucks reach the border faster.", "happened_on": str(date.today())}))["id"]


async def test_a_refused_source_is_closed_and_the_rule_closes_unknown_ones():
    researcher, reviewer, writer = await staff("researcher"), await staff("reviewer"), await staff("content_editor")
    ok = {"live": True, "read_it": True, "note": "I read it there."}
    sid, host = await add(researcher)
    await reviewer.post(f"/research/register/{sid}/decide", {"decision": "refused", "note": "It copies notices from others."})
    r = await reviewer.call("POST", f"/desk/feed/headlines/{await headline(writer, host)}/status", ok)
    assert r.status_code == 409 and r.json()["error"]["code"] == "source_refused"
    unknown = await headline(writer, "nobody-knows.example.com")
    await reviewer.put("/research/register/rule", {"only_confirmed": True, "note": "We start with this rule."})
    try:
        r = await reviewer.call("POST", f"/desk/feed/headlines/{unknown}/status", ok)
        assert r.status_code == 409 and r.json()["error"]["code"] == "source_not_confirmed"
        good, there = await add(researcher)
        await reviewer.post(f"/research/register/{good}/decide", GOOD)
        await reviewer.post(f"/desk/feed/headlines/{await headline(writer, there)}/status", ok)
        await sql("update data_sources set confirm_again_on = current_date where id = %(i)s returning id", i=good)
        assert (await reviewer.call("POST", f"/desk/feed/headlines/{await headline(writer, there)}/status", ok)).status_code == 409
    finally:
        await reviewer.put("/research/register/rule", {"only_confirmed": False, "note": "Back to how it was."})
    await reviewer.post(f"/desk/feed/headlines/{unknown}/status", ok)
    found = await reviewer.get("/research/register")
    assert "nobody-knows.example.com" in " ".join(h["host"] for h in found["unknown"])
    shown = await reviewer.get("/research/register/items?host=news.nobody-knows.example.com")
    assert [x["kind"] for x in shown["items"]] == ["headline"]


async def test_the_register_covers_every_fact_and_stays_closed_for_others():
    boss = await staff("super_admin")
    d = await boss.get("/research/register")
    kinds = {k for h in [*d["unknown"], *d["sources"]] for k in h["kinds"]}
    assert {"trade_rule", "industry_fact", "gap_fact", "mineral", "trade_area"} <= kinds and d["numbers"]["live"] > 0
    assert not {s["code"] for s in d["sources"]} & {"member", "official", "official_site"}
    assert (await (await sign_up()).call("GET", "/research/register")).status_code == 404
    clerk = await staff("support")
    assert (await clerk.call("PUT", "/research/register/rule", {"only_confirmed": True, "note": "Not my work."})).status_code == 403

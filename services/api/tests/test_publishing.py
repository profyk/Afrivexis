from datetime import date

from app.publishing import scheduled

from .conftest import sign_up, soon, sql, staff


async def test_wording_goes_live_and_can_be_restored(anon):
    ed, pub = await staff("content_editor"), await staff("reviewer")
    before = (await anon.get("/site"))["fields"]["home.title"]
    c = await ed.post("/desk/site/fields/home.title", {"value": "New heading"})
    assert (await anon.get("/site"))["fields"]["home.title"] == before
    assert (await ed.call("POST", f"/desk/site/changes/{c['id']}/publish", {})).status_code == 403
    await pub.post(f"/desk/site/changes/{c['id']}/publish", {})
    assert (await anon.get("/site"))["fields"]["home.title"] == "New heading"
    old = next(h for h in await ed.get("/desk/site/fields/home.title/history") if h["value"] == before)
    r = await pub.post(f"/desk/site/changes/{old['id']}/restore")
    await pub.post(f"/desk/site/changes/{r['id']}/publish", {})
    assert (await anon.get("/site"))["fields"]["home.title"] == before


async def test_wrong_kinds_of_value_are_refused():
    s = await staff("super_admin")
    for key, v in [("home.title", ""), ("home.title", "x" * 200), ("contact.email", "not an email"), ("home.steps", [{"title": "A", "url": "javascript:alert(1)"}]), ("app.ios_url", "http://x.example")]:
        assert (await s.call("POST", f"/desk/site/fields/{key}", {"value": v})).status_code == 422, key


async def test_company_details_need_a_second_person(anon):
    a, b = await staff("super_admin"), await staff("super_admin")
    c = await a.post("/desk/site/fields/contact.email", {"value": "hello@example.org"})
    assert (await a.call("POST", f"/desk/site/changes/{c['id']}/publish", {})).status_code == 403
    await b.post(f"/desk/site/changes/{c['id']}/publish", {})
    assert (await anon.get("/site"))["fields"]["contact.email"] == "hello@example.org"


async def test_scheduled_wording(anon):
    a = await staff("super_admin")
    c = await a.post("/desk/site/fields/home.intro", {"value": "Later text"})
    await a.post(f"/desk/site/changes/{c['id']}/publish", {"publish_at": soon(1)})
    await scheduled()
    assert (await anon.get("/site"))["fields"]["home.intro"] != "Later text"
    await sql("update site_changes set publish_at = now() - interval '1 minute' where id = %(i)s returning id", i=c["id"])
    await scheduled()
    assert (await anon.get("/site"))["fields"]["home.intro"] == "Later text"


async def test_notices(anon):
    s = await staff("super_admin")
    n = await s.post("/desk/site/notices", {"title": "Slow today", "ends_at": soon(1), "level": "incident"})
    assert not (await anon.get("/site"))["notices"]
    await s.post(f"/desk/site/notices/{n['id']}/status", {"status": "live"})
    assert (await anon.get("/site"))["notices"][0]["title"] == "Slow today"
    await s.post(f"/desk/site/notices/{n['id']}/status", {"status": "ended"})


async def test_legal_change_asks_people_to_accept_again(anon):
    member, writer, lawyer = await sign_up(), await staff("compliance_officer"), await staff("compliance_officer")
    assert (await member.get("/me"))["legal_to_accept"] == []

    async def version(v, **kw):
        a = await writer.post("/desk/content", {"kind": "legal", "slug": "terms", "title": "Terms of use", "body": f"Text {v}", "version": v, **kw})
        assert (await writer.call("POST", f"/desk/content/{a['id']}/status", {"status": "published", "note": "Ready to go"})).status_code == 403
        await lawyer.post(f"/desk/content/{a['id']}/status", {"status": "published", "note": "Reviewed"})
    await version("t-1", change_summary="First version")
    assert (await member.get("/me"))["legal_to_accept"] == []      # not marked as a material change
    await version("t-2", change_summary="We now charge for exports", material_change=True)
    need = (await member.get("/me"))["legal_to_accept"]
    assert need[0]["version"] == "t-2" and need[0]["change_summary"] == "We now charge for exports"
    assert await sql("select 1 from email_outbox where user_id = %(u)s and subject like 'Terms of use%%'", u=member.id)
    assert (await member.call("POST", "/me/accept", {"document": "terms", "version": "t-1"})).status_code == 409
    assert (await member.post("/me/accept", {"document": "terms", "version": "t-2"}))["legal_to_accept"] == []
    assert (await anon.get("/content/legal/terms?version=t-1"))["body"] == "Text t-1"
    late = await sign_up()
    assert (await late.get("/me"))["legal_to_accept"] == []
    assert (await lawyer.get("/desk/compliance"))["documents"][0]["accepted"] >= 1


async def test_reports_need_method_and_sources():
    a, b = await staff("reviewer"), await staff("reviewer")
    r = await a.post("/desk/content", {"kind": "report", "slug": "r1", "title": "Report", "body": "x"})
    go = {"status": "published", "note": "Looks fine"}
    assert (await b.call("POST", f"/desk/content/{r['id']}/status", go)).json()["error"]["code"] == "sources_missing"
    await a.put(f"/desk/content/{r['id']}", {"kind": "report", "slug": "r1", "title": "Report", "body": "x", "methodology": "m", "limitations": "l", "data_period": "2025", "confidence": "low", "sources": [{"title": "S", "url": "https://example.org"}]})
    await b.post(f"/desk/content/{r['id']}/status", go)


async def test_compliance_register_incidents_and_privacy_messages(anon):
    c, s = await staff("compliance_officer"), await staff("support")
    item = (await c.get("/desk/compliance"))["register"][0]
    assert (await c.call("PUT", f"/desk/compliance/register/{item['id']}", {"status": "done"})).status_code == 422
    await c.put(f"/desk/compliance/register/{item['id']}", {"status": "in_progress", "due_on": date.today().isoformat(), "owner_user": c.id})
    inc = {"title": "Lost laptop", "kind": "personal_data", "severity": "high", "details": "Details here", "discovered_at": soon(-1), "status": "closed"}
    assert (await c.call("POST", "/desk/compliance/incidents", inc)).json()["error"]["code"] == "not_reported"
    await c.post("/desk/compliance/incidents", {**inc, "status": "open"})
    ref = (await anon.post("/site/contact", {"topic": "privacy", "name": "A", "email": "a@example.com", "message": "Please delete my details"}))["ref"]
    assert ref not in str(await s.get("/desk/site/inbox"))
    m = next(m for m in (await c.get("/desk/site/inbox"))["items"] if m["ref"] == ref)
    await c.post(f"/desk/site/inbox/{m['id']}", {"status": "done", "reply": "Your details are deleted."})

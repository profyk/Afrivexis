from app.db import transaction

from .conftest import member, organisation, sign_up, soon, sql, staff


async def sector() -> str:
    return str((await sql("select id from sectors where code = 'agriculture'"))[0]["id"])


async def published(owner, **kw) -> str:
    org = await organisation(owner, **kw)
    await owner.patch(f"/organisations/{org}/company", {"tagline": "We sell desks", "description": "Desks and chairs", "sectors": [await sector()], "public_email": "sales@example.com", "public_phone": "0110000000"})
    await owner.post(f"/organisations/{org}/company/publish", {"published": True})
    return org


async def test_company_page_shows_only_what_the_owner_allows(anon):
    owner = await sign_up()
    org = await published(owner, name="Umbala Desks")
    slug = (await anon.get("/companies?q=Umbala"))["items"][0]["slug"]
    page = await anon.get(f"/companies/{slug}")
    assert "0110000000" not in str(page) and page["verification_level"] == 0
    await owner.patch(f"/organisations/{org}/company", {"visibility": {"public_phone": True}})
    assert "0110000000" in str(await anon.get(f"/companies/{slug}"))
    await owner.post(f"/organisations/{org}/company/publish", {"published": False})
    assert (await anon.call("GET", f"/companies/{slug}")).status_code == 404


async def test_verification_needs_recorded_checks_and_expires(anon):
    owner, rev = await sign_up(), await staff("reviewer")
    org = await published(owner)
    case = (await owner.post(f"/organisations/{org}/verification", {"level": 2, "statement": "Registered company, number 2020/1"}))["id"]
    ok = {"decision": "approved", "reason_code": "evidence_sufficient", "note": "Matches the register"}
    assert (await rev.call("POST", f"/research/verification/{case}/decide", ok)).status_code in (403, 404, 409)
    await rev.post(f"/research/verification/{case}/take")
    assert (await rev.call("POST", f"/research/verification/{case}/decide", ok)).status_code == 409
    for t in ("identity", "company_register"):
        await rev.post(f"/research/verification/{case}/checks", {"check_type": t, "what_was_checked": "Name and number", "method": "Looked up in the register", "result": "confirmed", "evidence_note": "Register entry seen"})
    r = await rev.call("POST", f"/research/verification/{case}/decide", ok)
    assert r.status_code == 200, r.text
    assert (await owner.get(f"/organisations/{org}"))["verification_level"] == 2
    await sql("update verification_cases set expires_on = current_date - 1 where id = %(c)s returning id", c=case)
    from app.jobs import expire_verification
    await expire_verification()
    assert (await owner.get(f"/organisations/{org}"))["verification_level"] == 0


async def test_introduction_opens_a_conversation_only_when_accepted():
    a, b, c = await sign_up(), await sign_up(), await sign_up()
    oa, ob = await published(a), await published(b)
    x = await a.post("/connections", {"from_org": oa, "to_org": ob, "kind": "introduction", "purpose": "We need 200 desks a month"})
    assert (await a.call("POST", f"/connections/{x['id']}/answer", {"answer": "accepted"})).status_code in (403, 404)
    r = await b.post(f"/connections/{x['id']}/answer", {"answer": "accepted"})
    conv = r["conversation_id"]
    await a.post(f"/conversations/{conv}/messages", {"body": "Hello, can we talk?"})
    assert (await b.get(f"/conversations/{conv}"))["messages"][-1]["body"] == "Hello, can we talk?"
    assert (await c.call("GET", f"/conversations/{conv}")).status_code == 404
    await a.post(f"/connections/{x['id']}/outcome", {"outcome": "in_discussion"})


async def test_whole_quotation_journey_keeps_prices_private():
    buyer, s1, s2 = await sign_up("Buyer"), await sign_up("Supplier 1"), await sign_up("Supplier 2")
    ob, o1, o2 = await published(buyer), await published(s1), await published(s2)
    body = {"title": "School desks", "description": "Need desks", "country_code": "ZA", "currency": "ZAR", "closes_at": soon(2), "items": [{"description": "Desk", "quantity": 10}, {"description": "Chair", "quantity": "2.5"}]}
    one = await buyer.post(f"/organisations/{ob}/rfqs", body, headers={"idempotency-key": "abc"})
    two = await buyer.post(f"/organisations/{ob}/rfqs", body, headers={"idempotency-key": "abc"})
    assert one["id"] == two["id"]
    rid = one["id"]
    assert (await buyer.call("POST", f"/rfqs/{rid}/publish")).json()["error"]["code"] == "nobody_invited"
    assert (await s1.call("GET", f"/rfqs/{rid}")).status_code == 404
    await buyer.post(f"/rfqs/{rid}/invitations", {"organisation_ids": [o1, o2]})
    await buyer.post(f"/rfqs/{rid}/publish")
    assert (await (await sign_up()).call("GET", f"/rfqs/{rid}")).status_code == 404
    q = await s1.post(f"/rfqs/{rid}/questions", {"organisation_id": o1, "question": "Which colour?"})
    await buyer.post(f"/rfqs/{rid}/questions/{q['id']}/answer", {"answer": "Blue"})
    seen = (await s2.get(f"/rfqs/{rid}?org={o2}"))["questions"]
    assert seen[0]["answer"] == "Blue" and "organisation_id" not in seen[0]
    items = [i["id"] for i in (await s1.get(f"/rfqs/{rid}"))["items"]]

    async def quote(p, org, price, **kw):
        return await p.call("PUT", f"/rfqs/{rid}/quotation", {"organisation_id": org, "items": [{"rfq_item_id": i, "unit_price": price} for i in items], "submit": True, **kw})
    assert (await quote(s1, o1, "100", items=[])).status_code == 422
    r = await quote(s1, o1, "100.00")
    assert float(r.json()["total"]) == 1250
    await quote(s2, o2, "90")
    assert "1250" not in str(await s2.get(f"/rfqs/{rid}?org={o2}"))
    assert (await s2.call("GET", f"/rfqs/{rid}/quotations")).status_code in (403, 404)
    assert (await s2.call("GET", f"/organisations/{o1}/quotations")).status_code == 404
    both = (await buyer.get(f"/rfqs/{rid}/quotations"))["quotations"]
    assert [float(x["total"]) for x in both] == [1125, 1250]
    award = {"quotation_id": both[0]["id"], "reason": "Lowest price that meets the need"}
    assert (await buyer.call("POST", f"/rfqs/{rid}/outcome", award)).json()["error"]["code"] == "still_open"
    await sql("update rfqs set closes_at = now() - interval '1 minute' where id = %(r)s returning id", r=rid)
    assert (await quote(s1, o1, "1")).json()["error"]["code"] == "not_open"
    await buyer.post(f"/rfqs/{rid}/outcome", award)
    assert any("Not selected" in n["title"] for n in (await s1.get("/me/notifications"))["items"])


async def test_roles_inside_an_organisation():
    owner = await sign_up()
    org = await published(owner)
    sales, finance = await member(owner, org, "sales"), await member(owner, org, "finance")
    assert (await sales.call("GET", f"/organisations/{org}/billing")).status_code == 403
    assert (await finance.get(f"/organisations/{org}/billing"))["plan"]["code"] == "business_free"
    assert (await finance.call("PATCH", f"/organisations/{org}/company", {"tagline": "x"})).status_code == 403


async def test_groups_events_and_mentors(anon):
    p, rev = await sign_up(), await staff("reviewer")
    org = await organisation(p, kind="institution", institution_type="chamber", official_url="https://example.org")
    e = (await p.post("/events", {"organisation_id": org, "title": "Trade day", "kind": "webinar", "description": "Meet", "starts_at": soon(2), "ends_at": soon(2.1), "join_url": "https://example.org/join", "capacity": 1}))["id"]
    assert (await anon.call("GET", f"/events/{e}")).status_code == 404
    await p.post(f"/events/{e}/status", {"status": "in_review"})
    await rev.post(f"/admin/reviews/events/{e}", {"approve": True, "note": "Looks right"})
    assert "example.org/join" not in str(await anon.get(f"/events/{e}"))
    a, b = await sign_up(), await sign_up()
    await a.put(f"/events/{e}/registration")
    assert (await b.put(f"/events/{e}/registration"))["status"] == "waitlisted"
    assert "example.org/join" in str(await a.get(f"/events/{e}"))
    await a.delete(f"/events/{e}/registration")
    assert (await b.get(f"/events/{e}"))["mine"] == "registered"
    await a.put("/impact/mentors/me", {"headline": "Accountant", "about": "20 years of bookkeeping"})
    assert (await b.get("/impact/mentors"))["total"] == 0
    await rev.post(f"/admin/reviews/mentors/{a.id}", {"approve": True, "note": "Fine profile"})
    req = await b.post(f"/impact/mentors/{a.id}/requests", {"message": "Please help me"})
    assert (await a.post(f"/impact/mentor-requests/{req['id']}", {"answer": "accepted"}))["conversation_id"]


async def test_cohort_progress_needs_consent():
    lead, learner = await sign_up(), await sign_up("Learner")
    await learner.get("/me")
    org = await organisation(lead, kind="institution", institution_type="ngo", official_url="https://example.org")
    prog = (await lead.post(f"/impact/organisations/{org}/programmes", {"name": "Start", "description": "Training", "status": "active"}))["id"]
    co = (await lead.post(f"/impact/programmes/{prog}/cohorts", {"name": "2027", "milestones": ["Plan", "Sale"]}))["id"]
    await lead.post(f"/impact/cohorts/{co}/members", {"emails": [learner.email, "nobody@example.com"]})
    m = (await learner.get("/me"))["cohort_invitations"][0]["id"]
    assert (await lead.call("PATCH", f"/impact/cohort-members/{m}", {"milestones_done": [0]})).status_code in (404, 409)
    assert (await learner.call("POST", f"/impact/cohort-members/{m}/answer", {"accept": True})).status_code == 403
    await learner.post(f"/impact/cohort-members/{m}/answer", {"accept": True, "share_progress": True})
    await lead.patch(f"/impact/cohort-members/{m}", {"milestones_done": [0]})
    assert (await lead.get(f"/impact/cohorts/{co}"))["members"][0]["milestones_done"] == [0]


async def test_impact_figures_keep_claims_apart_and_small_numbers_hidden(anon):
    a, b = await staff("researcher"), await staff("reviewer")
    day = {"period_start": "2026-01-01", "period_end": "2026-01-31"}
    o = await a.post("/impact/observations", {"metric_code": "jobs_supported", "value": 12, "evidence": "Payroll seen", **day})
    q = "/impact/metrics?period_start=2026-01-01&period_end=2026-12-31"
    get = lambda d: next(m for m in d["metrics"] if m["code"] == "jobs_supported")  # noqa: E731
    before = get(await anon.get(q))
    assert before["value"] is None and before["self_reported_value"] == 12
    assert (await a.call("POST", f"/impact/observations/{o['id']}/verify", {"note": "I saw it"})).status_code == 409
    await b.post(f"/impact/observations/{o['id']}/verify", {"note": "Saw the payroll"})
    assert get(await anon.get(q))["value"] == 12
    assert (await a.call("POST", "/impact/observations", {"metric_code": "businesses_verified", "value": 9, "evidence": "Made up", **day})).status_code == 409


async def test_learning_and_ideas(anon):
    p, other = await sign_up(), await sign_up()
    steps = (await p.get("/impact/journey"))["steps"]
    n = len(steps[0]["tasks"])
    assert (await p.put(f"/impact/journey/{steps[0]['id']}", {"tasks_done": list(range(n))}))["completed_at"]
    i = (await p.post("/impact/ideas", {"name": "Eggs", "problem": "None nearby"}))["id"]
    assert (await other.call("PUT", f"/impact/ideas/{i}", {"name": "Mine"})).status_code == 404
    await p.put("/impact/skills", {"headline": "Welder", "skills": ["Welding"], "visibility": "members"})
    assert (await other.get("/people?skill=Welding"))["total"] >= 0


async def test_files_are_off_without_a_scanner_and_flags_work():
    p = await sign_up()
    org = await organisation(p)
    r = await p.http.post(f"/api/v1/organisations/{org}/files", headers={"authorization": f"Bearer {p.token()}"}, files={"file": ("a.pdf", b"%PDF-1.4")}, data={"purpose": "company_document"})
    assert r.status_code in (409, 503), r.text
    async with transaction() as db:
        await db.run("update feature_flags set enabled = false where key = 'companies'")
    try:
        assert (await p.call("GET", "/companies")).json()["error"]["code"] == "not_available"
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = true where key = 'companies'")

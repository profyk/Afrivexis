"""One merchant account for everyone who posts: joining, posting, answers and the list of posts."""
from .conftest import member, organisation, sign_up, soon, sql, staff
from .test_investment import PAGE

OFFER = {"category": "work", "type": "job", "title": "Baker wanted for the early shift", "description": "Start at four in the morning.", "country_code": "ZA", "pay": "paid", "closes_at": soon(20), "own_offer": True, "accepts_applications": True}


async def test_one_person_posts_an_offer_and_reads_the_answers(anon):
    p, reader = await sign_up("Zodwa"), await sign_up("Reader")
    org = await organisation(p, name="Zodwa Bakes", kind="individual", company_types=["retailer"])
    mine = (await p.get("/me"))["organisations"][0]
    assert mine["kind"] == "individual" and mine["company_types"] == ["retailer"]
    post = (await p.post("/opportunities/submit", {**OFFER, "organisation_id": org}))["id"]
    assert (await anon.call("GET", f"/opportunities/{post}")).status_code == 404  # nothing shows before a person looked

    a = await staff("reviewer")
    await a.post(f"/research/opportunities/{post}/status", {"status": "verified_active", "note": "Called the baker", "source_opened": True, "dates_checked": True})
    seen = await anon.get(f"/opportunities/{post}")
    assert seen["buyer_name"] == "Zodwa Bakes" and seen["own_offer"] and seen["poster"]["kind"] == "individual" and seen["poster"]["slug"] is None
    assert any(n["title"].startswith("Your post is live") for n in (await p.get("/me/notifications"))["items"])

    await reader.post(f"/opportunities/{post}/apply", {"message": "I have baked for ten years"})
    posts = await p.get(f"/organisations/{org}/posts")
    assert posts["live"] == 1 and posts["waiting"] == 1 and posts["items"][0]["answers"] == 1 and posts["items"][0]["link"] == f"/orgs/{org}/listings/{post}"

    # A change goes back to a reviewer, and closing tells the people who applied.
    await p.put(f"/opportunities/submitted/{post}", {**OFFER, "title": "Baker wanted for the late shift", "organisation_id": org})
    assert (await anon.call("GET", f"/opportunities/{post}")).status_code == 404
    await p.post(f"/opportunities/submitted/{post}/close")
    assert (await p.call("POST", f"/opportunities/submitted/{post}/close")).json()["error"]["code"] == "not_open"
    assert any("was closed" in n["title"] for n in (await reader.get("/me/notifications"))["items"])


async def test_an_offer_needs_a_way_to_answer_and_public_bodies_always_link_to_their_notice():
    p = await sign_up()
    org, city = await organisation(p), await organisation(p, kind="institution", institution_type="government", official_url="https://city.example.org")
    async def refused(**kw) -> str:
        r = await p.call("POST", "/opportunities/submit", {**OFFER, "organisation_id": org, **kw})
        assert r.status_code == 422, r.text
        return next(iter(r.json()["error"]["fields"]))
    assert await refused(accepts_applications=False) == "submission_instructions"
    assert await refused(own_offer=False) == "source_url"
    assert await refused(organisation_id=city) == "source_url"


async def test_posts_stay_inside_the_account_and_follow_the_role():
    owner, stranger = await sign_up(), await sign_up()
    org = await organisation(owner)
    await owner.post("/opportunities/submit", {**OFFER, "organisation_id": org})
    await owner.post(f"/organisations/{org}/offerings", {"kind": "product", "name": "Bread", "is_public": True})
    await owner.put("/investment/pages", {**PAGE, "organisation_id": org})
    rfq = {"title": "Flour", "description": "Cake flour", "country_code": "ZA", "currency": "ZAR", "closes_at": soon(2), "items": [{"description": "Flour", "quantity": 5}]}
    await owner.post(f"/organisations/{org}/rfqs", rfq)
    await owner.post("/events", {"organisation_id": org, "title": "Open day", "kind": "workshop", "description": "See the ovens", "starts_at": soon(3), "ends_at": soon(4)})
    kinds = {x["kind"]: x["status"] for x in (await owner.get(f"/organisations/{org}/posts"))["items"]}
    assert kinds == {"opportunity": "under_review", "offering": "hidden", "investor_page": "hidden", "rfq": "draft", "event": "in_review"}
    post = (await sql("select id from opportunities where submitted_by_org = %(o)s", o=org))[0]["id"]
    assert (await stranger.call("GET", f"/organisations/{org}/posts")).status_code == 404
    assert (await stranger.call("POST", f"/opportunities/submitted/{post}/close")).status_code == 404
    reader = await member(owner, org, "readonly")
    assert (await reader.get(f"/organisations/{org}/posts"))["items"] == []


async def test_investor_pages_belong_to_a_merchant_account_and_one_person_can_grow_into_a_business():
    p = await sign_up()
    assert "organisation_id" in (await p.call("PUT", "/investment/pages", {**PAGE, "kind": "individual"})).json()["error"]["fields"]
    org = await organisation(p, kind="individual")
    assert "kind" in (await p.call("PUT", "/investment/pages", {**PAGE, "organisation_id": org})).json()["error"]["fields"]
    await p.put("/investment/pages", {**PAGE, "kind": "individual", "organisation_id": org})
    assert (await p.patch(f"/organisations/{org}", {"kind": "registered", "registration_number": "2026/1"}))["kind"] == "registered"
    assert (await p.call("PATCH", f"/organisations/{org}", {"kind": "institution"})).status_code == 422

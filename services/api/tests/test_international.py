"""Sellers outside Africa: stricter checks, a plan and a person who looks at every product, and African suppliers first."""
import pytest

from .conftest import grant, organisation, sign_up, soon, sql, staff

PRODUCT = {"kind": "product", "name": "Maize mill, 2 tonnes an hour", "description": "Electric hammer mill with a steel frame.", "condition": "new", "made_in": "IN", "delivers_to": ["ZA", "ZM"], "delivery_terms": "CIF", "price_from": 4200, "currency": "USD", "price_unit": "each", "lawful": True}
SELLER = {"kind": "registered", "country_code": "IN", "registration_number": "U12345MH2010", "official_url": "https://example.com", "buys": False}


async def sector(code="manufacturing"):
    return str((await sql("select id from sectors where code = %(c)s", c=code))[0]["id"])


async def seller(name="Pune Mills", **kw):
    owner = await sign_up(name)
    return owner, await organisation(owner, name, **{**SELLER, **kw})


async def check(owner, org, kinds=("company_register", "identity", "address", "sanctions")):
    reviewer = await staff("reviewer")
    case = (await owner.post(f"/organisations/{org}/verification", {"level": 2, "statement": "Our number is in the national register."}))["id"]
    await reviewer.post(f"/research/verification/{case}/take")
    for k in kinds:
        await reviewer.post(f"/research/verification/{case}/checks", {"check_type": k, "what_was_checked": k, "method": "Looked it up", "result": "confirmed", "evidence_note": "Seen today"})
    return reviewer, case


OK = {"decision": "approved", "reason_code": "evidence_sufficient", "note": "Everything matches"}


async def open_seller(name="Pune Mills", **product):
    """A seller who has done every step, with one approved product."""
    owner, org = await seller(name)
    reviewer, case = await check(owner, org)
    await reviewer.post(f"/research/verification/{case}/decide", OK)
    await grant(org, "international")
    await owner.patch(f"/organisations/{org}/company", {"tagline": "Mills for grain", "description": "We make mills.", "sectors": [await sector()]})
    await owner.post(f"/organisations/{org}/company/publish", {"published": True})
    pid = (await owner.post(f"/organisations/{org}/offerings", {**PRODUCT, "sector_id": await sector(), **product}))["id"]
    await approve(pid)
    return owner, org, pid


async def approve(pid, person=None):
    editor = person or await staff("super_admin")
    row = next(x for x in await editor.get("/desk/products") if x["id"] == pid)
    return await editor.post(f"/desk/products/{pid}", {"approve": True, "note": "Real product, legal goods", "version": row["updated_at"], "looked": True, "allowed": True})


async def found(anon, **q):
    return await anon.get("/products", params={"q": "maize mill", **q})


async def test_a_seller_abroad_must_be_a_company_we_can_check(anon):
    p = await sign_up()
    for change in ({"kind": "informal", "registration_number": None}, {"registration_number": None}, {"official_url": None}, {"country_code": "KE"}, {"country_code": "KP"}):
        r = await p.call("POST", "/organisations", {"name": "Far Works", "supplies": True, **SELLER, **change})
        assert r.status_code == 422, change
    owner, org = await seller()
    o = await owner.get(f"/organisations/{org}")
    assert o["international"] and o["supplies"] and not o["buys"] and o["plan"]["code"] is None
    assert {"company.edit", "quote.manage", "network.request"} <= set(o["permissions"]) and not {"opps.submit", "rfq.manage", "events.manage", "investment.manage", "api.manage"} & set(o["permissions"])
    me = next(x for x in (await owner.get("/me"))["organisations"] if x["id"] == org)
    assert set(me["permissions"]) == set(o["permissions"])
    for change in ({"buys": True}, {"kind": "informal"}, {"official_url": None}):
        assert (await owner.call("PATCH", f"/organisations/{org}", change)).status_code == 409, change
    meta = await anon.get("/meta")
    assert {"ZA", "KE"} <= {c["code"] for c in meta["countries"]} and not {"IN", "CN"} & {c["code"] for c in meta["countries"]}
    assert "IN" in {c["code"] for c in meta["seller_countries"]}
    assert (await anon.call("GET", "/growth/countries/IN")).status_code == 404


async def test_what_a_seller_abroad_cannot_do():
    owner, org = await seller()
    buyer = await sign_up()
    other = await organisation(buyer, supplies=True)
    assert (await owner.call("POST", f"/organisations/{org}/stories", {"kind": "update", "title": "Our news", "summary": "Something about our mills", "body": "Text", "topic": "business"})).status_code == 403
    assert (await owner.call("POST", "/connections", {"from_org": org, "to_org": other, "purpose": "Buy our mills"})).status_code == 403
    assert (await owner.call("GET", f"/organisations/{org}/rfqs")).status_code in (403, 404)
    assert (await owner.call("POST", f"/organisations/{org}/company/publish", {"published": True})).status_code == 409
    for missing in ("description", "condition", "made_in", "delivers_to", "delivery_terms", "lawful", "sector_id"):
        body = {**PRODUCT, "sector_id": await sector()}
        body.pop(missing)
        r = await owner.call("POST", f"/organisations/{org}/offerings", body)
        assert r.status_code == 422 and missing in r.json()["error"]["fields"], r.text
    assert (await owner.call("POST", f"/organisations/{org}/offerings", {**PRODUCT, "sector_id": await sector(), "delivers_to": ["FR"]})).status_code == 422
    assert (await owner.call("POST", f"/organisations/{org}/offerings", {**PRODUCT, "review_status": "approved"})).status_code == 422


async def test_the_company_check_needs_every_part_and_lasts_a_year():
    owner, org = await seller()
    r = await owner.call("POST", f"/organisations/{org}/verification", {"level": 3, "statement": "Check our licence please"})
    assert r.status_code == 409
    reviewer, case = await check(owner, org, ("company_register", "identity", "address"))
    r = await reviewer.call("POST", f"/research/verification/{case}/decide", OK)
    assert r.status_code == 409 and "sanctions" in r.text
    await reviewer.post(f"/research/verification/{case}/checks", {"check_type": "sanctions", "what_was_checked": "UN list", "method": "Searched the official list", "result": "confirmed", "evidence_note": "No match"})
    assert (await reviewer.call("POST", f"/research/verification/{case}/decide", {**OK, "valid_days": 500})).status_code == 422
    await reviewer.post(f"/research/verification/{case}/decide", OK)
    # A checked company without a plan is still not public, and a plan for African members does not fit.
    assert not (await owner.get(f"/organisations/{org}/selling"))["open"]
    boss = await staff("super_admin")
    assert (await boss.call("POST", "/admin/subscriptions", {"plan_code": "business", "organisation_id": org, "note": "wrong plan"})).status_code == 422
    await boss.post("/admin/subscriptions", {"plan_code": "international", "organisation_id": org, "note": "pilot seller"})
    assert (await owner.get(f"/organisations/{org}/selling"))["open"]
    african = await organisation(await sign_up())
    assert (await boss.call("POST", "/admin/subscriptions", {"plan_code": "international", "organisation_id": african, "note": "wrong plan"})).status_code == 422


async def test_paying_does_not_replace_the_check(anon):
    owner, org = await seller("Paid Only")
    await grant(org, "international")
    assert (await owner.call("POST", f"/organisations/{org}/company/publish", {"published": True})).status_code == 409
    await sql("update company_profiles set published = true where organisation_id = %(o)s returning 1", o=org)
    assert (await anon.get("/companies", params={"q": "Paid Only"}))["total"] == 0


async def test_african_suppliers_come_first(anon):
    owner, abroad, pid = await open_seller("Aaa Global Mills")
    local = await sign_up()
    org = await organisation(local, "Zulu Mills")
    await local.patch(f"/organisations/{org}/company", {"tagline": "Mills", "description": "We make mills.", "sectors": [await sector()]})
    await local.post(f"/organisations/{org}/company/publish", {"published": True})
    mine = (await local.post(f"/organisations/{org}/offerings", {"kind": "product", "name": "Maize mill for villages", "description": "Made in Durban"}))["id"]
    d = await found(anon)
    ids = [x["id"] for x in d["items"]]
    assert ids.index(mine) < ids.index(pid) and [x["international"] for x in d["items"]] == sorted(x["international"] for x in d["items"])
    assert all(x["international"] for x in (await found(anon, origin="international"))["items"])
    assert mine in [x["id"] for x in (await found(anon, delivers_to="ZA"))["items"]] and pid not in [x["id"] for x in (await found(anon, delivers_to="NG"))["items"]]
    page = await anon.get(f"/products/{pid}")
    assert page["international"] and mine in [x["id"] for x in page["african"]] and "search" not in page
    assert (await anon.get(f"/products/{mine}"))["african"] == []
    names = [c["name"] for c in (await anon.get("/companies", params={"q": "mills"}))["items"]]
    assert names.index("Zulu Mills") < names.index("Aaa Global Mills")
    assert [(x["kind"], x["status"]) for x in (await owner.get(f"/organisations/{abroad}/posts"))["items"]] == [("offering", "published")]
    assert f"/products/{pid}" in [x["path"] for x in await anon.get("/meta/sitemap/products")]


async def test_a_change_needs_a_new_look(anon):
    owner, org, pid = await open_seller("Change Mills")
    await owner.put(f"/organisations/{org}/offerings/{pid}", {**PRODUCT, "sector_id": await sector(), "name": "Maize mill with diesel engine"})
    assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
    assert (await anon.get("/companies/change-mills"))["offerings"] == []
    editor = await staff("super_admin")
    row = next(x for x in await editor.get("/desk/products") if x["id"] == pid)
    yes = {"approve": True, "note": "Looks right", "version": row["updated_at"], "looked": True, "allowed": True}
    assert (await editor.call("POST", f"/desk/products/{pid}", {**yes, "allowed": False})).status_code == 409
    await owner.put(f"/organisations/{org}/offerings/{pid}", {**PRODUCT, "sector_id": await sector(), "name": "Maize mill, changed again"})
    assert (await editor.call("POST", f"/desk/products/{pid}", yes)).status_code == 409
    await editor.post(f"/desk/products/{pid}", {**yes, "approve": False, "note": "The picture is of another brand"})
    assert (await owner.get(f"/organisations/{org}/selling"))["products"][0]["review_note"] == "The picture is of another brand"
    assert (await owner.call("POST", f"/desk/products/{pid}", yes)).status_code == 404


@pytest.mark.parametrize("how", ["update verification_cases set expires_on = current_date - 1 where organisation_id = %(o)s returning 1", "update subscriptions set ends_at = now() - interval '1 minute' where organisation_id = %(o)s returning 1",
                                 "update organisations set status = 'suspended' where id = %(o)s returning 1"])
async def test_products_hide_when_a_rule_stops_holding(anon, how):
    _, org, pid = await open_seller("Ending Mills")
    await anon.get(f"/products/{pid}")
    await sql(how, o=org)
    assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
    assert org not in [c["id"] for c in (await anon.get("/companies", params={"q": "Ending Mills"}))["items"]]


async def test_closing_a_country_hides_its_sellers(anon):
    _, org, pid = await open_seller("Country Mills")
    boss = await staff("super_admin")
    try:
        await boss.put("/admin/seller-countries/IN", {"may_sell": False, "note": "New trade rules"})
        assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
        assert "IN" not in {c["code"] for c in (await anon.get("/meta"))["seller_countries"]}
        assert (await boss.call("PUT", "/admin/seller-countries/ZA", {"may_sell": True, "note": "Not a seller country"})).status_code == 404
        assert (await boss.call("PUT", "/admin/countries/IN", {"status": "active"})).status_code == 404
    finally:
        await boss.put("/admin/seller-countries/IN", {"may_sell": True, "note": "Open again"})
    await anon.get(f"/products/{pid}")


async def test_the_buyer_decides_whether_sellers_abroad_may_quote():
    owner, org, _ = await open_seller("Quote Mills")
    buyer = await sign_up()
    b = await organisation(buyer)
    body = {"title": "Two maize mills", "description": "For a cooperative", "visibility": "public", "country_code": "ZA", "currency": "USD", "closes_at": soon(), "items": [{"description": "Mill", "quantity": 2}]}

    async def ask(**kw):
        rid = (await buyer.post(f"/organisations/{b}/rfqs", {**body, **kw}))["id"]
        return rid, await buyer.call("POST", f"/rfqs/{rid}/invitations", {"organisation_ids": [org]})
    local, invited = await ask()
    assert invited.status_code == 404
    await buyer.post(f"/rfqs/{local}/publish")
    item = (await owner.get(f"/rfqs/{local}"))["items"][0]["id"]
    offer = {"organisation_id": org, "items": [{"rfq_item_id": item, "unit_price": 4000}], "submit": True}
    assert (await owner.call("PUT", f"/rfqs/{local}/quotation", offer)).status_code == 403
    assert (await owner.call("POST", f"/rfqs/{local}/questions", {"organisation_id": org, "question": "Which voltage?"})).status_code == 403
    world, invited = await ask(international=True)
    assert invited.status_code == 201
    await buyer.post(f"/rfqs/{world}/publish")
    offer["items"][0]["rfq_item_id"] = (await owner.get(f"/rfqs/{world}"))["items"][0]["id"]
    await owner.put(f"/rfqs/{world}/quotation", offer)
    q = (await buyer.get(f"/rfqs/{world}/quotations"))["quotations"][0]
    assert q["supplier"]["international"] and q["supplier"]["country_code"] == "IN"


async def test_a_buyer_starts_the_contact():
    owner, org, _ = await open_seller("Contact Mills")
    buyer = await sign_up()
    b = await organisation(buyer)
    c = await buyer.post("/connections", {"from_org": b, "to_org": org, "purpose": "Price for two mills to Durban"})
    assert (await owner.post(f"/connections/{c['id']}/answer", {"answer": "accepted"}))["conversation_id"]


async def test_the_switch_hides_everything_abroad(anon):
    _, _, pid = await open_seller("Switch Mills")
    await sql("update feature_flags set enabled = false where key = 'international_sellers' returning 1")
    try:
        assert (await anon.call("GET", f"/products/{pid}")).status_code == 404
        assert (await anon.get("/meta"))["seller_countries"] == []
        assert (await (await sign_up()).call("POST", "/organisations", {"name": "Late Works", "supplies": True, **SELLER})).status_code == 422
    finally:
        await sql("update feature_flags set enabled = true where key = 'international_sellers' returning 1")

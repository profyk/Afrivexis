from app import files

from .conftest import organisation, sign_up, sql, staff

PAGE = {"name": "Savanna Fund", "kind": "fund", "about": "We back food businesses", "instruments": ["equity"], "stages": ["trading"], "country_codes": ["ZA"], "amount_min": 100000, "amount_max": 900000, "audience": "public",
        "facts": {"legal_name": "Savanna Fund (Pty) Ltd", "fund_size": "R20 million"}, "understood_risks": True}
CASE = {"title": "Second bakery oven", "summary": "We bake bread", "use_of_funds": "An oven", "risks": "Flour prices", "instruments": ["equity", "loan"], "stage": "trading", "amount_min": 250000, "facts": {"owners": "Two sisters", "turnover_last_year": "R1.2 million"}}


async def run_check(did: str, a, b, outcome="passed"):
    await a.post(f"/desk/diligence/{did}/take")
    for i in (await a.get(f"/desk/diligence/{did}"))["items"]:
        await a.put(f"/desk/diligence/{did}/items/{i['id']}", {"result": "confirmed", "source_checked": "Official register"})
    r = await a.post(f"/desk/diligence/{did}/finish", {"outcome": "passed", "note": "All facts match"})
    assert r["status"] == "second_review"
    assert (await a.call("POST", f"/desk/diligence/{did}/decide", {"outcome": "passed", "note": "Approve my own"})).status_code == 403
    await b.post(f"/desk/diligence/{did}/decide", {"outcome": outcome, "note": "Second look done"})


async def test_both_sides_are_checked_then_meet(anon):
    fund, baker = await sign_up("Fund manager"), await sign_up("Baker")
    a, b = await staff("reviewer"), await staff("reviewer")
    of, ob = await organisation(fund), await organisation(baker)
    pid = (await fund.put("/investment/pages", {**PAGE, "organisation_id": of}))["id"]
    assert (await fund.call("POST", f"/investment/pages/{pid}/publish", {"published": True})).json()["error"]["code"] == "check_needed"
    assert (await fund.call("GET", "/investment/cases")).json()["error"]["code"] == "check_needed"
    did = (await fund.post(f"/investment/pages/{pid}/check"))["id"]
    await a.post(f"/desk/diligence/{did}/take")
    assert (await a.call("POST", f"/desk/diligence/{did}/finish", {"outcome": "passed", "note": "Skip the checks"})).json()["error"]["code"] == "items_open"
    await run_check(did, a, b)
    await fund.post(f"/investment/pages/{pid}/publish", {"published": True})
    listed = (await anon.get("/investment/directory"))["items"]
    page = await anon.get(f"/investment/directory/{listed[0]['slug']}")
    assert "Legal existence" in page["checks"]["confirmed"] and "not a recommendation" in page["checks"]["statement"]

    # Everyday edits show at once. A key fact waits, and the checked fact stays on the page.
    r = await fund.put("/investment/pages", {**PAGE, "organisation_id": of, "about": "We also back farms", "facts": {**PAGE["facts"], "fund_size": "R900 million"}})
    assert r["key_facts_waiting"]
    page = await anon.get(f"/investment/directory/{listed[0]['slug']}")
    assert page["about"] == "We also back farms" and page["fund_size"] == "R20 million"
    again = (await sql("select id from diligence_cases where investor_id = %(p)s and reason = 'key_facts_changed'", p=pid))[0]["id"]
    await run_check(str(again), a, b, "not_passed")
    assert (await anon.get(f"/investment/directory/{listed[0]['slug']}"))["fund_size"] == "R20 million"

    await baker.put(f"/investment/organisations/{ob}/case", CASE)
    await run_check((await baker.post(f"/investment/organisations/{ob}/case/check"))["id"], a, b)
    await baker.post(f"/investment/organisations/{ob}/case/publish", {"published": True})
    c = (await fund.get("/investment/cases"))["items"][0]
    assert c["amount_min"] is None and "R1.2" not in str(c) and set(c["fit"]["fits"]) == {"Country", "Stage", "Kind of support", "Amount"}
    assert (await (await sign_up()).call("GET", "/investment/cases")).status_code == 409
    assert (await baker.get(f"/investment/organisations/{ob}/case"))["matches"][0]["name"] == "Savanna Fund"
    pair = (await a.get("/desk/diligence/matches"))[0]
    await a.post("/desk/diligence/matches", {"case_id": pair["case_id"], "investor_id": pair["investor_id"]})
    x = await fund.post("/investment/contacts", {"case_id": c["id"], "investor_id": pid, "message": "Can we visit?"})
    assert (await fund.call("POST", f"/investment/contacts/{x['id']}", {"answer": "accepted"})).status_code == 409
    conv = (await baker.post(f"/investment/contacts/{x['id']}", {"answer": "accepted"}))["conversation_id"]
    await fund.post(f"/conversations/{conv}/messages", {"body": "Thank you"})
    c = (await fund.get("/investment/cases"))["items"][0]
    assert c["figures"]["turnover_last_year"] == "R1.2 million"

    await sql("update investor_profiles set check_expires_on = current_date - 1 where id = %(p)s returning id", p=pid)
    assert (await anon.get("/investment/directory"))["total"] == 0


async def test_rules_and_checklist_can_be_changed():
    boss, p = await staff("super_admin"), await sign_up()
    await boss.post("/desk/diligence/checklist", {"subject": "investor", "title": "Extra", "guidance": "Look closely", "required": False})
    new = {"check_before_publishing": False, "recheck_key_facts": True, "second_reviewer": True, "valid_months": 6}
    await boss.put("/desk/diligence/rules", new)
    try:
        pid = (await p.put("/investment/pages", {**PAGE, "kind": "individual", "organisation_id": await organisation(p, kind="individual")}))["id"]
        await p.post(f"/investment/pages/{pid}/publish", {"published": True})
    finally:
        await boss.put("/desk/diligence/rules", {**new, "check_before_publishing": True, "valid_months": 12})


async def test_a_pitch_deck_goes_only_to_chosen_investors(monkeypatch):
    async def link(f, seconds=60):
        return f"https://files.test/{f['filename']}"
    monkeypatch.setattr(files, "link", link)
    fund, second, baker, outsider = await sign_up("Deck fund"), await sign_up("Second fund"), await sign_up("Deck baker"), await sign_up("Outsider")
    a, b = await staff("reviewer"), await staff("reviewer")
    ob = await organisation(baker)
    pages = []
    for who, name in ((fund, "Deck Fund"), (second, "Second Deck Fund")):
        pid = (await who.put("/investment/pages", {**PAGE, "name": name, "organisation_id": await organisation(who)}))["id"]
        await run_check((await who.post(f"/investment/pages/{pid}/check"))["id"], a, b)
        await who.post(f"/investment/pages/{pid}/publish", {"published": True})
        pages.append(pid)
    uid = (await sql("select created_by from organisations where id = %(o)s", o=ob))[0]["created_by"]
    deck, newer, private = [str((await sql("insert into files (organisation_id, uploaded_by, purpose, path, filename, mime, size_bytes, sha256, scanned_at) values (%(o)s, %(u)s, %(p)s, gen_random_uuid()::text, %(n)s, 'application/pdf', 10, 'x', now()) returning id", o=ob, u=uid, p=p, n=n))[0]["id"])
                            for p, n in (("pitch_deck", "deck.pdf"), ("pitch_deck", "newer.pdf"), ("company_document", "bank.pdf"))]
    path, body = f"/investment/organisations/{ob}/deck", {"file_id": deck, "investor_ids": [pages[0]], "message": "Please read our plan"}
    await baker.put(f"/investment/organisations/{ob}/case", CASE)
    assert (await baker.call("POST", path, body)).json()["error"]["code"] == "check_needed"
    await run_check((await baker.post(f"/investment/organisations/{ob}/case/check"))["id"], a, b)
    await baker.post(f"/investment/organisations/{ob}/case/publish", {"published": True})
    assert (await outsider.call("POST", path, body)).status_code in (403, 404)
    assert (await baker.call("POST", path, {**body, "file_id": private})).status_code == 404  # only a file uploaded as a pitch deck
    assert (await baker.call("POST", path, {**body, "investor_ids": [ob]})).status_code == 422
    assert (await baker.post(path, body)) == {"sent": 1, "skipped": []}
    assert (await baker.post(path, body)) == {"sent": 0, "skipped": ["Deck Fund"]}  # the same deck is never sent twice

    got = (await fund.get(f"/investment/pages/{pages[0]}/contacts"))[0]
    assert got["deck"] == "deck.pdf" and got["message"] == "Please read our plan" and got["deck_opened_at"] is None
    assert await second.get(f"/investment/pages/{pages[1]}/contacts") == []
    door = f"/investment/contacts/{got['id']}/deck"
    for stranger in (second, outsider):
        assert (await stranger.call("GET", door)).status_code == 404 and (await stranger.call("GET", f"/files/{deck}")).status_code == 404
    await baker.get(door)  # the business looks at its own deck, which does not count as opened
    assert (await baker.get(f"/investment/organisations/{ob}/case"))["interests"][0]["deck_opened_at"] is None
    assert (await fund.get(door))["url"].endswith("deck.pdf")
    assert (await baker.get(f"/investment/organisations/{ob}/case"))["interests"][0]["deck_opened_at"]

    assert (await baker.post(path, {**body, "file_id": newer}))["sent"] == 1
    got = (await fund.get(f"/investment/pages/{pages[0]}/contacts"))[0]
    assert got["deck"] == "newer.pdf" and got["deck_opened_at"] is None
    assert (await fund.call("DELETE", door)).status_code in (403, 404)
    await baker.call("DELETE", door)
    assert (await fund.call("GET", door)).status_code == 404
    await fund.post(f"/investment/contacts/{got['id']}", {"answer": "accepted"})
    await baker.post(path, body)
    await sql("update investor_profiles set check_expires_on = current_date - 1 where id = %(p)s returning id", p=pages[0])
    assert (await fund.call("GET", door)).status_code == 409  # the investor's own check ran out

    await baker.post(path, {**body, "investor_ids": [pages[1]]})
    x = (await second.get(f"/investment/pages/{pages[1]}/contacts"))[0]
    await second.post(f"/investment/contacts/{x['id']}", {"answer": "declined"})
    assert (await second.call("GET", f"/investment/contacts/{x['id']}/deck")).status_code == 404
    assert (await baker.call("POST", path, {**body, "file_id": newer, "investor_ids": [pages[1]]})).json()["sent"] == 0  # no means no

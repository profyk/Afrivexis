from .conftest import organisation, sign_up, sql, staff

BODY = {"title": "Saving for beginners", "summary": "Three short lessons", "topic": "saving", "starts_on": "2026-01-01", "ends_on": "2099-01-01",
        "parts": [{"kind": "lesson", "title": "Why save", "body": "Because things break."}, {"kind": "video", "title": "Watch", "url": "https://example.org/v"}]}


async def test_bank_campaign_from_draft_to_figures(anon):
    bank, rev = await sign_up(), await staff("reviewer")
    org = await organisation(bank, kind="institution", institution_type="bank", official_url="https://bank.example.org")
    assert (await bank.call("POST", f"/organisations/{org}/campaigns", {**BODY, "offer_text": "Open an account today"})).status_code == 422
    c = (await bank.post(f"/organisations/{org}/campaigns", BODY))["id"]
    slug = (await bank.get(f"/organisations/{org}/campaigns"))[0]["slug"]
    assert (await anon.call("GET", f"/campaigns/{slug}")).status_code == 404
    assert (await bank.call("POST", f"/my-campaigns/{c}/status", {"status": "in_review"})).json()["error"]["code"] == "not_confirmed"
    await sql("update organisations set institution_status = 'approved' where id = %(o)s returning id", o=org)
    await bank.post(f"/my-campaigns/{c}/status", {"status": "in_review"})
    ok = {"approve": True, "note": "Read all of it"}
    assert (await rev.call("POST", f"/desk/campaigns/{c}", ok)).status_code == 409
    assert (await bank.call("POST", f"/desk/campaigns/{c}", ok)).status_code == 404
    await rev.post(f"/desk/campaigns/{c}", {**ok, "teaching_is_neutral": True, "links_opened": True})
    page = await anon.get(f"/campaigns/{slug}")
    assert page["sponsor"] and "review_note" not in page and (await anon.get("/campaigns"))["total"] == 1
    a = await sign_up()
    for p in page["parts"]:
        me = await a.put(f"/campaigns/{slug}/me", {"part_id": p["id"]})
    assert me["completed_at"] and not me["shared_contact_at"]
    own = await bank.get(f"/my-campaigns/{c}")
    assert own["shared"] == [] and own["figures"] == {"joined": None, "completed": None} and a.email not in str(own)
    await a.put(f"/campaigns/{slug}/me", {"share_contact": True})
    assert (await bank.get(f"/my-campaigns/{c}"))["shared"][0]["email"] == a.email
    await a.put(f"/campaigns/{slug}/me", {"share_contact": False})
    assert (await bank.get(f"/my-campaigns/{c}"))["shared"] == []
    assert (await a.call("GET", f"/my-campaigns/{c}")).status_code == 404
    assert (await bank.call("PUT", f"/my-campaigns/{c}", BODY)).json()["error"]["code"] == "stop_first"
    await bank.post(f"/my-campaigns/{c}/status", {"status": "stopped"})
    await bank.call("PUT", f"/my-campaigns/{c}", BODY)
    assert (await anon.call("GET", f"/campaigns/{slug}")).status_code == 404

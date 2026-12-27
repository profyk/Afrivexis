import time

import jwt

from app.config import settings
from app.db import transaction

from .conftest import Person, member, organisation, sign_up, sql, staff


async def test_sign_up_records_age_and_consent():
    p = await sign_up("Thandi")
    me = await p.get("/me")
    assert me["display_name"] == "Thandi" and me["staff"] is None
    docs = {r["document"] for r in await sql("select document from user_consents where user_id = %(u)s", u=p.id)}
    assert docs == {"adult", "terms", "privacy", "marketing"}


async def test_unconfirmed_email_and_missing_answers_are_stopped():
    assert (await (await sign_up(confirmed=False)).call("GET", "/me")).json()["error"]["code"] == "email_not_confirmed"
    p = await sign_up(meta={})
    for path in ("/opportunities/saved", "/me"):  # the apps ask for /me first, and send the person to the last step of joining
        r = await p.call("GET", path)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "finish_sign_up")
    assert (await p.call("POST", "/me/complete", {"display_name": "A", "adult": False, "accept_terms": True})).status_code == 422
    await p.post("/me/complete", {"display_name": "A", "adult": True, "accept_terms": True})
    assert (await p.get("/me"))["display_name"] == "A"


async def test_bad_tokens_are_refused(anon):
    p = await sign_up()
    now = int(time.time())
    base = {"sub": p.id, "aud": "authenticated", "iss": f"{settings().supabase_url}/auth/v1", "exp": now + 60}
    bad = [jwt.encode(base, "x" * 40, algorithm="HS256"), jwt.encode({**base, "exp": now - 5}, settings().supabase_jwt_secret, algorithm="HS256"), jwt.encode({**base, "aud": "anon"}, settings().supabase_jwt_secret, algorithm="HS256"),
           jwt.encode({**base, "iss": "https://evil.example"}, settings().supabase_jwt_secret, algorithm="HS256"), jwt.encode(base, None, algorithm="none"), "nonsense"]
    for t in bad:
        assert (await anon.call("GET", "/me", headers={"authorization": f"Bearer {t}"})).status_code == 401


async def test_org_roles_and_last_owner():
    owner = await sign_up()
    org = await organisation(owner)
    outsider, reader = await sign_up(), await member(owner, org, "readonly")
    assert (await outsider.call("GET", f"/organisations/{org}")).status_code == 404
    assert (await reader.call("PATCH", f"/organisations/{org}", {"name": "New"})).status_code == 403
    mine = next(m for m in (await owner.get(f"/organisations/{org}/members"))["members"] if m["user_id"] == owner.id)
    r = await owner.call("PUT", f"/organisations/{org}/members/{mine['id']}/roles", {"roles": ["admin"]})
    assert r.status_code == 409, r.text


async def test_invitation_goes_only_to_its_address():
    owner = await sign_up()
    org = await organisation(owner)
    friend, thief = await sign_up(), await sign_up()
    await friend.get("/me")
    await owner.post(f"/organisations/{org}/invitations", {"email": friend.email, "roles": ["sales"]})
    inv = (await friend.get("/me"))["invitations"][0]
    assert (await thief.call("POST", "/invitations/answer", {"accept": True, "id": inv["id"]})).status_code in (403, 404)
    await friend.post("/invitations/answer", {"accept": True, "id": inv["id"]})
    assert (await friend.get("/me"))["organisations"][0]["roles"] == ["sales"]


async def test_team_size_follows_the_plan():
    owner = await sign_up()
    org = await organisation(owner)
    codes = [(await owner.call("POST", f"/organisations/{org}/invitations", {"email": f"p{i}@example.com", "roles": ["sales"]})).status_code for i in range(4)]
    assert codes == [201, 201, 402, 402]


async def test_export_and_delete_now():
    p = await sign_up("Gone Soon")
    await p.post("/impact/ideas", {"name": "Bakery"})
    assert (await p.post("/me/export"))["business_ideas"][0]["name"] == "Bakery"
    old = Person(p.id, p.email, signed_in_ago=3600)
    assert (await old.call("POST", "/me/delete", {"when": "now"})).json()["error"]["code"] == "confirm_sign_in"


async def test_suspension_appeal_needs_a_different_person():
    mod, support, p = await staff("moderator", "support"), await staff("support"), await sign_up()
    await p.get("/me")
    await mod.post(f"/admin/users/{p.id}/suspend", {"reason_code": "spam", "note": "Sent the same message to 200 people"})
    assert (await p.call("GET", "/opportunities/saved")).json()["error"]["code"] == "account_suspended"
    assert (await p.get("/me"))["suspension"]["decision_note"]
    case = await p.post("/me/appeal", {"details": "This was a mistake, my nephew used my phone."})
    assert (await mod.call("POST", f"/admin/cases/{case['id']}", {"decision": "overturn", "note": "Fine by me"})).status_code == 403
    await support.post(f"/admin/cases/{case['id']}", {"decision": "overturn", "note": "The explanation checks out"})
    assert (await p.get("/opportunities/saved")) == []


async def test_institutions_rule_can_be_switched():
    p = await sign_up()
    org = await organisation(p, kind="institution", institution_type="ngo", official_url="https://example.org")
    assert (await p.get(f"/organisations/{org}"))["institution_status"] == "pending"
    body = {"name": "Skills", "description": "Training"}
    await p.post(f"/impact/organisations/{org}/programmes", body)
    async with transaction() as db:
        await db.run("update feature_flags set enabled = true where key = 'institutions_wait_for_approval'")
    try:
        assert (await p.call("POST", f"/impact/organisations/{org}/programmes", body)).status_code == 403
    finally:
        async with transaction() as db:
            await db.run("update feature_flags set enabled = false where key = 'institutions_wait_for_approval'")

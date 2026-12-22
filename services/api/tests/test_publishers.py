from .conftest import organisation, sign_up, soon, sql, staff


async def ministry(domain="health.example.org"):
    p, boss = await sign_up("Official"), await staff("support", "reviewer", "super_admin")
    org = await organisation(p, kind="institution", institution_type="government", official_url=f"https://{domain}")
    return p, boss, org


def notice(**kw):
    return {"category": "procurement", "type": "tender", "title": "Supply of clinic beds", "description": "Beds for six clinics", "buyer_name": "Department of Health", "country_code": "ZA",
            "closes_at": soon(20), "source_url": "https://www.health.example.org/tenders/1", "external_id": "H-1", **kw}


async def test_an_official_body_posts_changes_awards_and_cancels(anon):
    p, boss, org = await ministry()
    grant = {"domains": ["Health.example.org"], "evidence": "Called the switchboard on the department website"}
    assert (await p.call("POST", f"/organisations/{org}/official", notice())).status_code == 403
    assert (await boss.call("PUT", f"/admin/organisations/{org}/official-publisher", grant)).json()["error"]["code"] == "approve_first"
    await sql("update organisations set institution_status = 'approved' where id = %(o)s returning id", o=org)
    assert (await p.call("PUT", f"/admin/organisations/{org}/official-publisher", grant)).status_code == 404
    await boss.put(f"/admin/organisations/{org}/official-publisher", grant)
    for url in ("https://health.example.org.evil.com/1", "https://evilhealth.example.org/1", "https://gmail.com/x"):
        assert (await p.call("POST", f"/organisations/{org}/official", notice(source_url=url))).status_code == 422
    assert (await p.call("POST", f"/organisations/{org}/official", notice(country_code="KE"))).status_code == 403
    n = await p.post(f"/organisations/{org}/official", notice())
    page = await anon.get(f"/opportunities/{n['id']}")
    assert page["official"] and page["status"] == "verified_active" and page["source_name"] == "Posted by the official body"
    fan = await sign_up()
    await fan.put(f"/opportunities/{n['id']}/save", {})
    r = await p.put(f"/organisations/{org}/official/{n['id']}", notice(closes_at=soon(30), note="We added ten days"))
    assert r["changed"] == ["closes_at"]
    assert any(x["title"].startswith("Changed") and x["body"] == "We added ten days" for x in (await fan.get("/me/notifications"))["items"])
    assert (await anon.get(f"/opportunities/{n['id']}"))["history"][0]["note"] == "We added ten days"
    win = {"winner_name": "Good Beds", "amount": "1200000.00", "currency": "ZAR", "awarded_on": "2026-12-20"}
    assert (await p.call("POST", f"/organisations/{org}/official/{n['id']}/awards", win)).json()["error"]["code"] == "still_open"
    await sql("update opportunities set closes_at = now() - interval '1 hour', status = 'closed' where id = %(i)s returning id", i=n["id"])
    await p.post(f"/organisations/{org}/official/{n['id']}/awards", win)
    assert (await anon.get(f"/opportunities/{n['id']}"))["awards"][0]["winner_name"] == "Good Beds"
    other = await sign_up()
    assert (await other.call("POST", f"/organisations/{org}/official/{n['id']}/cancel", {"reason": "Not mine at all"})).status_code == 404
    await p.post(f"/organisations/{org}/official/{n['id']}/cancel", {"reason": "Budget was withdrawn"})
    assert (await anon.get(f"/opportunities/{n['id']}"))["status"] == "cancelled"
    await sql("update organisations set publisher_until = current_date - 1 where id = %(o)s returning id", o=org)
    assert (await p.call("POST", f"/organisations/{org}/official", notice(external_id="H-2"))).status_code == 403


async def test_spreadsheet_and_system_posting(anon):
    p, boss, org = await ministry("roads.example.org")
    await sql("update organisations set institution_status = 'approved' where id = %(o)s returning id", o=org)
    await boss.put(f"/admin/organisations/{org}/official-publisher", {"domains": ["roads.example.org"], "evidence": "Letter checked with the head office"})
    row = {"category": "funding", "type": "scholarship", "title": "Engineering scholarship", "source_url": "https://roads.example.org/s", "external_id": "S1"}
    bad = await p.post(f"/organisations/{org}/official/import", {"rows": [row, {**row, "title": "x" * 3000}, row], "publish": True})
    assert not bad["published"] and {b["row"] for b in bad["problems"]} == {2, 3}
    assert (await p.post(f"/organisations/{org}/official/import", {"rows": [row]}))["ready"] == 1
    assert (await p.post(f"/organisations/{org}/official/import", {"rows": [row], "publish": True}))["created"] == 1
    assert (await p.post(f"/organisations/{org}/official/import", {"rows": [row], "publish": True}))["updated"] == 1
    assert (await anon.get("/opportunities?type=scholarship"))["total"] == 1
    k = await p.post(f"/organisations/{org}/api-keys", {"name": "Website", "scopes": ["notices:write"]})
    h = {"x-api-key": k["key"]}
    body = notice(source_url="https://roads.example.org/t", external_id="T9")
    r = await anon.call("POST", "/api/partner/v1/notices", body, headers=h)
    assert r.status_code == 201 and r.json()["created"], r.text
    assert not (await anon.call("POST", "/api/partner/v1/notices", body, headers=h)).json()["created"]
    assert (await anon.call("GET", "/api/partner/v1/opportunities", headers=h)).status_code == 403
    assert (await anon.call("POST", "/api/partner/v1/notices/cancel", {"external_id": "T9", "reason": "Published in error"}, headers=h)).status_code == 200
    q = await sign_up()
    o2 = await organisation(q)
    assert (await q.call("POST", f"/organisations/{o2}/api-keys", {"name": "x", "scopes": ["notices:write"]})).json()["error"]["code"] == "not_official"

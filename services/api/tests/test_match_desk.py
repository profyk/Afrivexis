"""What our own team sees of the matching."""
from .conftest import sign_up, sql, staff
from .test_matching import pair


async def test_only_the_team_that_keeps_the_industries_sees_it():
    member, helper = await sign_up(), await staff("support")
    for p, answer in ((member, 404), (helper, 403)):  # someone outside the team doesn't even learn that the page exists
        for path in ("/admin/matching", "/admin/matching/words"):
            assert (await p.call("GET", path)).status_code == answer
        assert (await p.call("PUT", "/admin/matching/words", {"word": "engrais bio", "means": "fertiliser"})).status_code == answer


async def test_the_numbers_come_from_what_happened_and_name_no_business():
    boss, (farmer, buyer, _, _, m, _) = await staff("super_admin"), await pair()
    before = await boss.get("/admin/matching")
    await farmer.put(f"/matches/{m}/feedback", {"organisation_id": buyer, "helpful": False, "reason": "wrong_amount"})
    lonely = await farmer.post(f"/organisations/{buyer}/needs", {"title": "Beehives of cedar", "country_code": "NG"})
    hidden = await farmer.post(f"/organisations/{buyer}/needs", {"title": "Something secret", "country_code": "NG", "visibility": "private"})
    now = await boss.get("/admin/matching")
    assert now["numbers"]["not_helpful"] == before["numbers"]["not_helpful"] + 1 and now["numbers"]["needs"] == before["numbers"]["needs"] + 2
    assert "wrong_amount" in {r["reason"] for r in now["reasons"]}
    ids = {n["id"] for n in now["nobody"]}
    assert lonely["id"] in ids and hidden["id"] not in ids
    assert buyer not in str(now) and now["worker"]["waiting"] >= 0


async def test_the_team_teaches_and_removes_a_word():
    boss = await staff("super_admin")
    assert await boss.put("/admin/matching/words", {"word": "  Pompe  Solaire ", "means": "Solar pump"}) == {"word": "pompe solaire", "means": "solar_pump"}
    assert [w["means"] for w in (await boss.get("/admin/matching/words?q=pompe solaire"))["items"]] == ["solar_pump"]
    await boss.put("/admin/matching/words", {"word": "pompe solaire", "means": "x2"}, 422)
    await boss.delete("/admin/matching/words/pompe solaire")
    await boss.delete("/admin/matching/words/pompe solaire", 404)
    assert len(await sql("select 1 from audit_logs where starts_with(action, 'matching.word')")) >= 2


async def test_the_team_sees_which_needs_only_a_seller_abroad_can_meet():
    boss, (*_, n) = await staff("super_admin"), await pair()
    before = (await boss.get("/admin/matching"))["numbers"]["only_abroad"]
    await sql("update business_matches set near = 'abroad' where need_id = %(n)s returning id", n=n)
    now = await boss.get("/admin/matching")
    assert now["numbers"]["only_abroad"] == before + 1 and next(x for x in now["nobody"] if x["id"] == n)["abroad"] is True

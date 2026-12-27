import hashlib
import io
import json
import re
from pathlib import Path

from PIL import Image

from app import files
from app.config import settings
from app.db import transaction

from .conftest import Person, sign_up, staff

BUNDLED = json.loads((Path(__file__).parents[3] / "supabase/content/minerals.json").read_text())
REPORT = {"kind": "mineral", "title": "Green stones near the river", "story": "After the rain I saw green stones in the bank. I took a photo and left them there.", "country_code": "ZA", "mineral": "emerald", "place": "Farm Boschkloof, second bend", "others": "My sister Lerato saw it first"}
SEND = {"true_words": True, "understands": True}


async def test_the_guide_says_the_same_with_and_without_the_backend():
    got = await Person().get("/minerals")
    assert [m["slug"] for m in got["minerals"]] == [m["slug"] for m in BUNDLED["minerals"]]
    for a, b in zip(got["minerals"], BUNDLED["minerals"], strict=True):
        assert {k: a[k] for k in b} == b
    assert {r["code"] for r in got["rules"]} == {r["code"] for r in BUNDLED["rules"]}


def test_every_picture_exists_and_every_fact_has_a_source():
    folder = Path(__file__).parents[3] / "packages/ui/public/minerals"
    used = {p["file"] for m in BUNDLED["minerals"] for p in m["pictures"]}
    assert used == {f.stem for f in folder.glob("*.webp")}
    for m in BUNDLED["minerals"]:
        assert m["places"] and m["uses"], m["slug"]   # every place names its own source
        assert all(p["source_url"].startswith("https://") for p in m["places"]) and all(p["alt"] and p["url"] for p in m["pictures"])


async def test_staff_correct_the_guide():
    editor = await staff("content_editor", "reviewer")
    row = next(m for m in await editor.get("/desk/minerals") if m["slug"] == "tin")
    body = {k: row[k] for k in ("name", "also", "kind", "looks", "tell", "uses", "mined", "careful", "active")}
    await editor.put("/desk/minerals/tin", {**body, "also": "cassiterite, tin stone", "note": "Added a common name"})
    assert next(m for m in (await Person().get("/minerals"))["minerals"] if m["slug"] == "tin")["also"] == "cassiterite, tin stone"
    place = {"place": "Erongo", "source_url": "https://pubs.usgs.gov/", "note": "From the yearbook"}
    await editor.put("/desk/minerals/tin/places/FR", place, ok=422)
    await editor.put("/desk/minerals/tin/places/LY", place)
    await editor.delete("/desk/minerals/tin/places/LY?note=Not+there+after+all")
    await editor.put("/desk/minerals/tin", {**body, "note": "Back to the first words"})
    await (await sign_up()).call("PUT", "/desk/minerals/tin", {**body, "note": "I should not"}, ok=404)


async def sent(p: Person, **more):
    r = await p.post("/credit/mine", {**REPORT, **more}, ok=201)
    await p.post(f"/credit/mine/{r['id']}/send", SEND)
    return r, await p.get(f"/credit/mine/{r['id']}")


async def test_a_report_gets_a_date_that_anybody_can_check_and_nobody_can_change():
    p = await sign_up("Thabo Finder")
    draft = await p.post("/credit/mine", REPORT, ok=201)
    assert re.fullmatch(r"AFX-[A-Z2-9]{4}-[A-Z2-9]{4}", draft["ref"])
    await p.put(f"/credit/mine/{draft['id']}", {**REPORT, "title": "Green stones"})
    for wrong in ({}, {"true_words": True}, {"understands": True}):
        await p.call("POST", f"/credit/mine/{draft['id']}/send", wrong, ok=422)
    await p.post(f"/credit/mine/{draft['id']}/send", SEND)
    await p.call("POST", f"/credit/mine/{draft['id']}/send", SEND, ok=409)
    await p.put(f"/credit/mine/{draft['id']}", REPORT, ok=409)
    await p.post(f"/credit/mine/{draft['id']}/steps", {"body": "I went back with my sister and took two more photos."}, ok=201)
    r = await p.get(f"/credit/mine/{draft['id']}")
    first, second = r["steps"]
    for s in r["steps"]:
        assert hashlib.sha256(s["record"].encode()).hexdigest() == s["digest"]
    assert json.loads(second["record"])["step_before"] == first["digest"]
    assert json.loads(first["record"])["report"]["place"] == REPORT["place"]
    visitor = Person()
    found = await visitor.get(f"/credit/check?ref={r['ref']}&digest={first['digest']}")
    assert found["match"] and set(found) == {"match", "made_at", "step", "by_staff"}
    assert (await visitor.get(f"/credit/check?ref={r['ref']}&digest={'0' * 64}")) == {"match": False}
    async with transaction() as db:
        try:
            await db.run("update credit_entries set made_at = now() - interval '1 year' where digest = %(d)s", d=first["digest"])
            raise AssertionError("a date was changed")
        except Exception as e:
            assert "cannot be changed" in str(e)
    async with transaction() as db:
        mail = await db.one("select body_text from email_outbox where user_id = %(u)s and subject like 'We received%%'", u=p.id)
    assert first["digest"] in mail["body_text"] and REPORT["place"] not in mail["body_text"]


async def test_a_report_stays_private_and_staff_see_the_place_only_when_allowed():
    p, other = await sign_up(), await sign_up()
    r, _ = await sent(p)
    for path in (f"/credit/mine/{r['id']}", f"/desk/credit/{r['id']}"):
        await other.get(path, ok=404)
    assert await other.get("/credit/mine") == []
    editor, reviewer = await staff("content_editor"), await staff("reviewer")
    await editor.get(f"/desk/credit/{r['id']}", ok=403)
    row = next(x for x in (await reviewer.get("/desk/credit?size=100"))["items"] if x["id"] == r["id"])
    assert not {"title", "story", "place", "user_id"} & set(row)
    seen = await reviewer.get(f"/desk/credit/{r['id']}")
    assert seen["place"] is None and seen["has_place"] and REPORT["place"] not in json.dumps(seen)
    await p.put(f"/credit/mine/{r['id']}/place", {"share_place": True})
    assert (await reviewer.get(f"/desk/credit/{r['id']}"))["place"] == REPORT["place"]
    assert len((await p.get(f"/credit/mine/{r['id']}"))["opened"]) == 1
    await reviewer.post(f"/desk/credit/{r['id']}/answer", {"body": "Thank you. Speak to the regional office of the department first."})
    mine = await p.get(f"/credit/mine/{r['id']}")
    assert mine["status"] == "answered" and mine["steps"][-1]["by_staff"]
    async with transaction() as db:
        assert await db.val("select count(*) from audit_logs where target_id = %(r)s and action = 'credit.opened'", r=r["id"]) == 2


async def test_drafts_and_own_reports_are_closed_to_staff():
    reviewer = await staff("reviewer")
    r = await (await sign_up()).post("/credit/mine", REPORT, ok=201)
    await reviewer.get(f"/desk/credit/{r['id']}", ok=404)
    finder = await sign_up(aal="aal2")  # wrote a report first and joined our team later
    own, _ = await sent(finder)
    await (await staff("reviewer", person=finder)).get(f"/desk/credit/{own['id']}", ok=409)


async def test_public_credit_needs_the_person_and_a_check():
    p, reviewer = await sign_up(), await staff("reviewer")
    r, _ = await sent(p, kind="invention", title="A stove that burns less wood", place="Workshop behind the clinic", protection="none", mineral=None)
    ask = {"name": "Thabo Finder", "title": "A stove that burns less wood", "story": "Thabo built a stove from clay and old tins. It needs half the wood.", "adult": True, "understands": True}
    assert (await p.call("PUT", f"/credit/mine/{r['id']}/honour", ask)).json()["error"]["fields"].keys() == {"open_invention"}
    ask["open_invention"] = True
    await p.put(f"/credit/mine/{r['id']}/honour", {**ask, "story": ask["story"] + " Workshop behind the clinic."}, ok=422)
    await p.put(f"/credit/mine/{r['id']}/honour", {**ask, "adult": False}, ok=422)
    await p.put(f"/credit/mine/{r['id']}/honour", ask)
    assert (await Person().get("/credit"))["total"] == 0
    await reviewer.call("POST", f"/desk/credit/{r['id']}/honour", {"show": True, "note": "Looks fine"}, ok=422)
    await reviewer.post(f"/desk/credit/{r['id']}/honour", {"show": True, "checked": "We saw photos of the stove. The saving is told by the person.", "note": "Photos match"})
    wall = await Person().get("/credit?kind=invention")
    assert [x["name"] for x in wall["items"]] == ["Thabo Finder"] and "report_id" not in wall["items"][0]
    slug = wall["items"][0]["slug"]
    assert (await Person().get(f"/credit/people/{slug}"))["checked"].startswith("We saw")
    assert any(x["path"].endswith(slug) for x in await Person().get("/meta/sitemap/credit"))
    await p.put(f"/credit/mine/{r['id']}/honour", {**ask, "story": ask["story"] + " Now with a lid."})   # new words are read again first
    await Person().get(f"/credit/people/{slug}", ok=404)
    await p.delete(f"/credit/mine/{r['id']}/honour")
    await reviewer.call("POST", f"/desk/credit/{r['id']}/honour", {"show": True, "checked": "We saw photos of it.", "note": "Too late"}, ok=409)


async def test_knowledge_needs_the_community():
    p = await sign_up()
    r, _ = await sent(p, kind="knowledge", mineral=None, place=None)
    ask = {"name": "The weavers", "title": "A way to dye", "story": "Our mothers used this bark for a deep red.", "adult": True, "understands": True}
    await p.put(f"/credit/mine/{r['id']}/honour", ask, ok=422)
    await p.put(f"/credit/mine/{r['id']}/honour", {**ask, "community": True})


async def test_wrong_reports_are_refused():
    p = await sign_up()
    for wrong in ({"country_code": "FR"}, {"mineral": "unobtainium"}, {"happened_on": "2999-01-01"}, {"story": "Too short"}, {"status": "sent"}):
        await p.call("POST", "/credit/mine", {**REPORT, **wrong}, ok=422)


async def test_pictures_lose_their_place_and_join_the_proof(monkeypatch):
    kept: dict[str, bytes] = {}

    async def store(data, mime, folder):
        kept[f"{folder}/{len(kept)}"] = data
        return f"{folder}/{len(kept) - 1}", hashlib.sha256(data).hexdigest()

    async def remove(paths, bucket=None):
        for x in paths:
            kept.pop(x)

    monkeypatch.setattr(files, "store", store)
    monkeypatch.setattr(files, "remove", remove)
    monkeypatch.setattr(settings(), "supabase_secret_key", "test")
    p = await sign_up()
    r = await p.post("/credit/mine", REPORT, ok=201)
    img, buf = Image.effect_noise((600, 400), 80).convert("RGB"), io.BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "SECRETPLACE"
    img.save(buf, "JPEG", exif=exif)

    async def add(ok=201):
        x = await p.http.post(f"/api/v1/credit/mine/{r['id']}/pictures", files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")}, data={"about": "The stones"}, headers={"authorization": f"Bearer {p.token()}"})
        assert x.status_code == ok, x.text
        return x.json()

    extra, stays = await add(), await add()
    assert b"SECRETPLACE" in buf.getvalue() and all(b"SECRETPLACE" not in v for v in kept.values())
    await p.delete(f"/credit/mine/{r['id']}/pictures/{extra['id']}")
    await p.post(f"/credit/mine/{r['id']}/send", SEND)
    await p.delete(f"/credit/mine/{r['id']}/pictures/{stays['id']}", ok=409)
    full = await p.get(f"/credit/mine/{r['id']}")
    assert [x["sha256"] for x in json.loads(full["steps"][0]["record"])["pictures"]] == [full["pictures"][0]["sha256"]]
    await p.delete(f"/credit/mine/{r['id']}")
    assert kept == {} and await p.get("/credit/mine") == []


async def test_an_account_takes_its_reports_along(monkeypatch):
    p = await sign_up()
    r, full = await sent(p)
    data = (await p.call("POST", "/me/export", {})).json()
    assert data["credit_reports"][0]["ref"] == r["ref"] and data["credit_steps"][0]["digest"] == full["steps"][0]["digest"]
    await p.post("/me/delete", {"when": "now"})
    async with transaction() as db:
        assert await db.val("select count(*) from credit_reports where user_id = %(u)s", u=p.id) == 0

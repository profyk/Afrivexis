"""Tutorials, news, pictures and videos from merchants."""
import hashlib
import hmac
import io
import json
import time

import pytest
from PIL import Image

from app import checks, mux, pictures
from app.config import settings
from app.jobs import empty_trash

from .conftest import organisation, sign_up, sql, staff

TUTORIAL = {"kind": "tutorial", "title": "How to price a loaf of bread", "summary": "Three steps to a price that pays you.", "body": "## Add up your costs\n\nFlour, power and your time.", "topic": "business"}


def photo(size=(3000, 1500), kind="JPEG", place=True) -> bytes:
    img, out = Image.new("RGB", size, "orange"), io.BytesIO()
    exif = Image.Exif()
    if place:
        exif[0x0112] = 6  # taken with the phone upright
        exif.get_ifd(0x8825)[1] = "S"  # where it was taken
    img.save(out, kind, exif=exif)
    return out.getvalue()


@pytest.fixture(autouse=True)
def video_site(monkeypatch):
    """Stands in for YouTube and Vimeo. A test sets what they answer."""
    says = {"answer": (None, "Our film")}

    async def ask(provider, key, seconds=0):
        if says["answer"] is None:
            raise checks.TryLater
        return says["answer"]
    monkeypatch.setattr(checks, "ask_site", ask)
    return says


@pytest.fixture
def store(monkeypatch):
    kept: dict[str, bytes] = {}

    async def put(name, body):
        kept[name] = body

    async def remove(paths, bucket=None):
        assert bucket == "media"
        for p in paths:
            kept.pop(p, None)
    monkeypatch.setattr(pictures, "put", put)
    monkeypatch.setattr("app.files.remove", remove)
    monkeypatch.setattr(settings(), "supabase_secret_key", "test")
    return kept


async def add(p, org, data=None, ok=201, **form):
    return await p.call("POST", f"/organisations/{org}/media/picture", files={"file": ("a.jpg", photo() if data is None else data)}, data={"about": "Fresh bread on a table", "rights": "true", **form}, ok=ok)


def test_a_picture_is_drawn_again_without_hidden_data():
    large, small, w, h, _, _ = pictures.draw(photo())
    assert (w, h) == (1200, 2400)
    for data, longest in ((large, 2400), (small, 640)):
        with Image.open(io.BytesIO(data)) as img:
            assert img.format == "WEBP" and max(img.size) == longest and not img.getexif() and "exif" not in img.info
    for bad in (b"<svg onload=alert(1)>", b"%PDF-1.7", photo()[:400], photo((50, 50))):
        with pytest.raises(Exception, match="picture"):
            pictures.draw(bad)


async def test_a_tutorial_with_a_picture_and_a_video_goes_live_after_a_check(anon, store):
    p = await sign_up("Zodwa")
    org = await organisation(p, name="Zodwa Teaches", kind="individual", company_types=["training_provider"])
    s = await p.post(f"/organisations/{org}/stories", TUTORIAL)
    pic = await add(p, org, place="story", target=s["id"])
    await p.post(f"/organisations/{org}/media/video", {"url": "https://youtu.be/dQw4w9WgXcQ?t=3", "about": "Watch me do it", "rights": True, "place": "story", "target": s["id"]})
    assert len(store) == 2 and (await anon.call("GET", f"/stories/{s['slug']}")).status_code == 404
    await p.post(f"/my-stories/{s['id']}/status", {"status": "in_review"})
    assert (await add(p, org, ok=None, place="story", target=s["id"])).json()["error"]["code"] == "in_review"  # nothing slips in behind the reviewer

    a = await staff("content_editor", "reviewer")
    row = next(x for x in (await a.get("/desk/stories"))["stories"] if x["id"] == s["id"])
    assert [m["kind"] for m in row["media"]] == ["picture", "video"]
    yes = {"approve": True, "note": "Clear and honest", "looked": True, "honest_label": True}
    assert (await a.call("POST", f"/desk/stories/{s['id']}", {**yes, "looked": False, "version": row["updated_at"]})).status_code == 409
    assert (await a.call("POST", f"/desk/stories/{s['id']}", {**yes, "version": "2026-01-01T00:00:00Z"})).json()["error"]["code"] == "changed"
    await a.post(f"/desk/stories/{s['id']}", {**yes, "version": row["updated_at"]})

    seen = await anon.get(f"/stories/{s['slug']}")
    assert seen["merchant"] == "Zodwa Teaches" and seen["merchant_page"] is None and seen["media"][0]["small"].endswith("-small.webp") and seen["media"][1]["video_id"] == "dQw4w9WgXcQ"
    card = next(x for x in (await anon.get("/stories?kind=tutorial&topic=business"))["items"] if x["slug"] == s["slug"])
    assert card["picture"] and card["has_video"] and "path" not in card
    assert any(x["kind"] == "story" and x["status"] == "live" for x in (await p.get(f"/organisations/{org}/posts"))["items"])

    await p.put(f"/my-stories/{s['id']}", {**TUTORIAL, "title": "How to price bread"})  # a change is checked again
    assert (await anon.call("GET", f"/stories/{s['slug']}")).status_code == 404
    await p.delete(f"/organisations/{org}/media/{pic['id']}")
    await empty_trash()
    assert not store


async def test_teaching_does_not_sell_and_news_names_its_source():
    p = await sign_up()
    org = await organisation(p)
    for change, field in (({"promotes": True}, "promotes"), ({"kind": "news"}, "source_url")):
        r = await p.call("POST", f"/organisations/{org}/stories", {**TUTORIAL, **change})
        assert r.status_code == 422 and field in r.json()["error"]["fields"]
    await p.post(f"/organisations/{org}/stories", {**TUTORIAL, "kind": "update", "promotes": True})
    empty = await p.post(f"/organisations/{org}/stories", {**TUTORIAL, "body": ""})
    assert (await p.call("POST", f"/my-stories/{empty['id']}/status", {"status": "in_review"})).json()["error"]["code"] == "empty"


async def test_pictures_on_a_page_wait_for_a_person_and_strangers_cannot_add_any(anon, store):
    p, stranger = await sign_up(), await sign_up()
    org, other = await organisation(p), await organisation(stranger)
    slug = (await sql("update app.company_profiles set published = true where organisation_id = %(o)s returning slug", o=org))[0]["slug"]
    product = await p.post(f"/organisations/{org}/offerings", {"kind": "product", "name": "Bread", "is_public": True})
    a_pic, b_pic = await add(p, org), await add(p, org, place="offering", target=product["id"])
    assert (await add(p, org, ok=None, rights="false")).status_code == 422
    assert (await add(stranger, org, ok=None)).status_code in (403, 404)
    assert (await add(stranger, other, ok=None, place="offering", target=product["id"])).status_code == 404
    assert (await stranger.call("DELETE", f"/organisations/{other}/media/{a_pic['id']}")).status_code == 404
    page = await anon.get(f"/companies/{slug}")
    assert page["media"] == [] and page["offerings"][0]["media"] == []

    a = await staff("content_editor", "reviewer")
    assert {a_pic["id"], b_pic["id"]} <= {m["id"] for m in (await a.get("/desk/stories"))["media"]}
    await a.post(f"/desk/media/{b_pic['id']}", {"approve": True})
    assert (await a.call("POST", f"/desk/media/{a_pic['id']}", {"approve": False})).status_code == 422
    await a.post(f"/desk/media/{a_pic['id']}", {"approve": False, "note": "This picture belongs to somebody else"})
    page = await anon.get(f"/companies/{slug}")
    assert page["media"] == [] and len(page["offerings"][0]["media"]) == 1
    await empty_trash()
    assert len(store) == 2  # the refused one is gone from storage too


@pytest.mark.parametrize("link,want", [("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=1", "dQw4w9WgXcQ"), ("https://m.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"), ("https://vimeo.com/123456789/abcdef1234", "123456789?h=abcdef1234"),
                                       ("https://evil.example/watch?v=dQw4w9WgXcQ", None), ("https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ", None), ("https://youtube.com/@channel", None), ("https://vimeo.com/about", None)])
def test_only_real_video_links_are_taken(link, want):
    from app.routers.stories import video
    if want:
        assert video(link)[1] == want
    else:
        with pytest.raises(Exception, match="YouTube or Vimeo"):
            video(link)


@pytest.fixture
def video_host(monkeypatch):
    """Stands in for Mux: remembers what we asked, and hands out numbers."""
    asked: list[tuple] = []

    async def call(method, path, body=None):
        asked.append((method, path, body))
        if method == "POST":
            n = f"up{len(asked)}-{time.time_ns()}"
            return {"id": n, "url": f"https://uploads.example/{n}"}
        return {"status": "asset_created", "asset_id": "asset1"} if method == "GET" else {}
    monkeypatch.setattr(mux, "call", call)
    for k, v in {"mux_token_id": "a", "mux_token_secret": "b", "mux_webhook_secret": "c"}.items():
        monkeypatch.setattr(settings(), k, v)
    return asked


async def give_plan(org, plan="business"):
    await sql("insert into app.subscriptions (organisation_id, plan_code) values (%(o)s, %(p)s) returning id", o=org, p=plan)


async def tell(anon, kind, data, secret=b"c", age=0):
    raw, stamp = json.dumps({"id": f"e{time.time_ns()}", "type": kind, "data": data}).encode(), int(time.time()) - age
    sig = hmac.new(secret, f"{stamp}.".encode() + raw, hashlib.sha256).hexdigest()
    return await anon.http.post("/webhooks/mux", content=raw, headers={"mux-signature": f"t={stamp},v1={sig}"})


async def test_an_uploaded_video_is_prepared_then_checked_and_leaves_mux_when_deleted(anon, video_host):
    p = await sign_up()
    org = await organisation(p)
    await give_plan(org)
    s = await p.post(f"/organisations/{org}/stories", TUTORIAL)
    want = {"about": "How we bake", "rights": True, "place": "story", "target": s["id"]}
    v = await p.post(f"/organisations/{org}/media/upload", want)
    assert video_host[0][2]["new_asset_settings"]["passthrough"] == v["id"] and video_host[0][2]["cors_origin"] == settings().web_url
    r = await p.call("POST", f"/my-stories/{s['id']}/status", {"status": "in_review"})
    assert r.json()["error"]["code"] == "not_ready"
    ready = {"id": "asset1", "passthrough": v["id"], "duration": 61.4, "playback_ids": [{"id": "play1", "policy": "public"}]}
    assert (await tell(anon, "video.asset.ready", ready, secret=b"wrong")).status_code == 401
    assert (await tell(anon, "video.asset.ready", ready, age=900)).status_code == 401
    assert (await tell(anon, "video.asset.ready", ready)).json() == {"ok": True}
    m = (await p.get(f"/organisations/{org}/media?place=story&target={s['id']}"))["items"][0]
    assert (m["status"], m["video_id"], m["seconds"]) == ("waiting", "play1", 61)
    await p.post(f"/my-stories/{s['id']}/status", {"status": "in_review"})
    await p.delete(f"/my-stories/{s['id']}")
    await empty_trash()
    assert ("DELETE", "/assets/asset1", None) in video_host and not await sql("select 1 from app.storage_trash where place = 'mux'")


async def test_videos_that_are_too_long_or_too_many_are_refused(anon, video_host, monkeypatch):
    p = await sign_up()
    org, body = await organisation(p), {"about": "Our workshop", "rights": True}
    assert (await p.call("POST", f"/organisations/{org}/media/upload", {**body, "rights": False})).status_code == 422
    await give_plan(org, "business")
    await sql("update app.plan_entitlements set value = 2 where plan_code = 'business' and key = 'video_uploads' returning value")
    first, second = [await p.post(f"/organisations/{org}/media/upload", body) for _ in range(2)]
    assert (await p.call("POST", f"/organisations/{org}/media/upload", body)).json()["error"]["code"] == "full"
    await tell(anon, "video.asset.ready", {"id": "a", "passthrough": first["id"], "duration": 3600, "playback_ids": [{"id": "x", "policy": "public"}]})
    assert [m["id"] for m in (await p.get(f"/organisations/{org}/media"))["items"]] == [second["id"]]
    monkeypatch.setattr(settings(), "mux_max_videos", 1)
    other = await sign_up()
    theirs = await organisation(other)
    await give_plan(theirs)
    assert (await other.call("POST", f"/organisations/{theirs}/media/upload", body)).json()["error"]["code"] == "full"
    await sql("update app.plan_entitlements set value = 5 where plan_code = 'business' and key = 'video_uploads' returning value")
    monkeypatch.setattr(settings(), "mux_token_id", "")
    assert (await p.call("POST", f"/organisations/{org}/media/upload", body)).json()["error"]["code"] == "videos_off"


async def test_only_a_paid_plan_opens_video_uploads_and_one_personal_plan_is_not_worth_more_with_more_accounts(anon, video_host):
    p = await sign_up()
    org, body = await organisation(p), {"about": "Our workshop", "rights": True}
    path = f"/organisations/{org}/media"
    assert (await p.get(path))["uploads"] == {"allowed": 0, "used": 0}
    r = await p.call("POST", f"{path}/upload", body)
    assert (r.status_code, r.json()["error"]["code"]) == (402, "plan_limit") and not video_host
    assert (await p.post(f"{path}/video", {**body, "url": "https://youtu.be/abcdefghijk"}))["id"]  # links work without a plan
    await sql("insert into app.subscriptions (user_id, plan_code) values (%(u)s, 'professional') returning id", u=p.id)
    for _ in range(2):
        await p.post(f"{path}/upload", body)
    second = await organisation(p)
    assert (await p.get(f"/organisations/{second}/media"))["uploads"] == {"allowed": 2, "used": 2}
    assert (await p.call("POST", f"/organisations/{second}/media/upload", body)).json()["error"]["code"] == "full"
    await sql("update app.subscriptions set ends_at = now() - interval '1 day' where user_id = %(u)s returning id", u=p.id)
    assert (await p.get(path))["uploads"]["allowed"] == 0


async def test_a_merchant_sees_plays_and_enquiries_but_not_who_watched(anon):
    p, q = await sign_up(), await sign_up()
    org, theirs = await organisation(p), await organisation(q)
    v = await p.post(f"/organisations/{org}/media/video", {"about": "Our workshop", "rights": True, "url": "https://youtu.be/abcdefghijk"})
    await anon.post(f"/media/{v['id']}/played")
    assert await sql("select plays from app.media where id = %(m)s", m=v["id"]) == [{"plays": 0}]  # nobody has checked it yet
    await sql("update app.media set status = 'shown', reviewed_by = %(u)s where id = %(m)s returning id", u=q.id, m=v["id"])
    for _ in range(3):
        await q.post(f"/media/{v['id']}/played")
    await sql("update app.company_profiles set published = true where organisation_id = any(%(l)s::uuid[]) returning slug", l=[org, theirs])
    await q.post("/connections", {"from_org": theirs, "to_org": org, "purpose": "We saw your film", "video": v["id"]})
    m = (await p.get(f"/organisations/{org}/media"))["items"][0]
    assert (m["plays"], m["enquiries"]) == (1, 1)


async def test_video_links_follow_the_plan_once_plans_are_on_sale_and_uploads_are_not_promised(anon, monkeypatch):
    monkeypatch.setattr(settings(), "mux_token_id", "")
    p = await sign_up()
    org = await organisation(p)
    path, body = f"/organisations/{org}/media", {"about": "Our workshop", "rights": True, "url": "https://youtu.be/abcdefghijk"}
    for _ in range(2):
        await p.post(f"{path}/video", body)
    assert (await p.get(path))["links"] == {"allowed": None, "used": 2}
    keys = {e["key"] for x in (await anon.get("/meta/pricing"))["plans"] for e in x["entitlements"]} | {x["key"] for x in (await p.get(f"/organisations/{org}/billing"))["limits"]}
    assert "video_links" in keys and "video_uploads" not in keys
    await sql("update app.feature_flags set enabled = true where key = 'billing' returning key")
    try:
        assert (await p.get(path))["links"] == {"allowed": 1, "used": 2}  # what is there stays
        assert (await p.call("POST", f"{path}/video", body)).json()["error"]["code"] == "plan_limit"
        await give_plan(org)
        await p.post(f"{path}/video", body)
        assert (await p.get(path))["links"] == {"allowed": 15, "used": 3}
    finally:
        await sql("update app.feature_flags set enabled = false where key = 'billing' returning key")

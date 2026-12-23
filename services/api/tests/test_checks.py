"""The free automatic check of pictures and videos."""
import io
import random

import httpx
import pytest
from PIL import Image, ImageDraw, ImageFilter

from app import checks, pictures

from .conftest import organisation, sign_up, sql, staff
from .test_stories import TUTORIAL, add, store, video_site  # noqa: F401


def scene(seed=1, size=(1600, 1200)) -> Image.Image:
    r, img = random.Random(seed), Image.new("RGB", size, "white")  # noqa: S311
    d = ImageDraw.Draw(img)
    for _ in range(60):
        x, y = r.randrange(size[0]), r.randrange(size[1])
        d.rectangle((x, y, x + r.randrange(60, 500), y + r.randrange(60, 400)), fill=tuple(r.randrange(256) for _ in range(3)))
    return img


def jpg(img: Image.Image, quality=90) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality)
    return out.getvalue()


def far(a: str, b: str) -> int:
    return sum(x != y for x, y in zip(a, b, strict=True))


def test_a_copy_in_another_size_looks_the_same_and_other_pictures_do_not():
    first = pictures.draw(jpg(scene()))[4]
    assert far(first, pictures.draw(jpg(scene().resize((700, 525)), 40))[4]) <= 4
    looks = [pictures.draw(jpg(scene(n)))[4] for n in range(2, 14)]
    assert all(far(first, x) > 4 for x in looks)


@pytest.mark.parametrize("img,want", [(scene(), []), (Image.new("RGB", (900, 900), "orange"), ["blank"]), (scene().point(lambda v: v // 8), ["dark"]), (scene().filter(ImageFilter.GaussianBlur(25)), ["blurred"])])
def test_poor_pictures_are_named(img, want):
    assert pictures.draw(jpg(img))[5] == want


async def desk(a, mid):
    return next(m for m in (await a.get("/desk/stories"))["media"] if m["id"] == mid)


def codes(m):
    return [w["code"] for w in m["warnings"]]


async def test_copies_scam_words_and_refused_pictures_reach_the_team_with_a_warning(anon, store):  # noqa: F811
    p, q, a = await sign_up(), await sign_up(), await staff("content_editor", "reviewer")
    org, other = await organisation(p), await organisation(q)
    clean = await add(p, org, jpg(scene(20)))
    assert clean["poor"] == [] and (await desk(a, clean["id"]))["check_status"] == "clear"
    copy = await add(q, other, jpg(scene(20).resize((800, 600)), 60))
    scam = await add(p, org, jpg(scene(21)), about="Pay a registration fee to get the tender")
    dark = await add(p, org, jpg(scene(22).point(lambda v: v // 8)))
    assert dark["poor"] == ["dark"]
    assert codes(await desk(a, copy["id"])) == ["copy"] and codes(await desk(a, scam["id"])) == ["scam_words"] and codes(await desk(a, dark["id"])) == ["dark"]
    order = [m["id"] for m in (await a.get("/desk/stories"))["media"]]
    assert order.index(copy["id"]) < order.index(clean["id"])  # what needs care comes first

    await a.post(f"/desk/media/{scam['id']}", {"approve": False, "note": "This asks for money"})
    back = await add(q, other, jpg(scene(21)))
    assert codes(await desk(a, back["id"])) == ["refused_before"]
    mine = (await q.get(f"/organisations/{other}/media"))["items"]
    assert all("warnings" not in m and m["status"] == "waiting" for m in mine)  # a warning blocks nothing, and the merchant does not see it


async def test_nothing_goes_live_without_a_person(anon, store):  # noqa: F811
    p = await sign_up()
    org = await organisation(p)
    slug = (await sql("update app.company_profiles set published = true where organisation_id = %(o)s returning slug", o=org))[0]["slug"]
    await add(p, org, jpg(scene(30)))
    await checks.due()
    assert (await anon.get(f"/companies/{slug}"))["media"] == []


async def test_several_refusals_and_a_caution_are_mentioned(store):  # noqa: F811
    p, a = await sign_up(), await staff("content_editor", "reviewer")
    org = await organisation(p)
    for n in range(3):
        m = await add(p, org, jpg(scene(40 + n)))
        await a.post(f"/desk/media/{m['id']}", {"approve": False, "note": "Not yours"})
    await sql("update app.organisations set caution_note = 'Be careful', caution_at = now() where id = %(o)s returning id", o=org)
    m = await add(p, org, jpg(scene(50)))
    assert codes(await desk(a, m["id"])) == ["caution", "often_refused"]


async def test_a_video_that_does_not_play_is_refused_at_once(video_site):  # noqa: F811
    p = await sign_up()
    org = await organisation(p)
    link = {"url": "https://youtu.be/aaaaaaaaaa1", "about": "Our workshop", "rights": True}
    for why in checks.BROKEN:
        video_site["answer"] = (why, "")
        r = await p.call("POST", f"/organisations/{org}/media/video", link)
        assert r.status_code == 422 and r.json()["error"]["fields"]["url"] == checks.BROKEN[why]
    assert (await p.get(f"/organisations/{org}/media"))["items"] == []


async def test_a_silent_video_site_is_asked_again_and_a_person_can_still_decide(video_site):  # noqa: F811
    p, a = await sign_up(), await staff("content_editor", "reviewer")
    org = await organisation(p)
    video_site["answer"] = None
    v = await p.post(f"/organisations/{org}/media/video", {"url": "https://youtu.be/aaaaaaaaaa2", "about": "Our workshop", "rights": True})
    assert (await desk(a, v["id"]))["check_status"] == "due"
    for _ in range(checks.TRIES):
        await sql("update app.media set check_next = now() where id = %(m)s returning id", m=v["id"])
        await checks.due()
    assert codes(await desk(a, v["id"])) == ["not_checked"]
    await sql("update app.media set check_status = 'due', check_tries = 0, check_next = now() where id = %(m)s returning id", m=v["id"])
    video_site["answer"] = (None, "Guaranteed tender for everyone")
    await checks.due()
    assert codes(await desk(a, v["id"])) == ["scam_words"]


async def test_a_public_video_that_stops_playing_is_taken_down_and_can_come_back(video_site):  # noqa: F811
    p, a = await sign_up(), await staff("content_editor", "reviewer")
    org = await organisation(p)
    path = f"/organisations/{org}/media"
    v = await p.post(f"{path}/video", {"url": "https://vimeo.com/123456780", "about": "Our workshop", "rights": True})
    await a.post(f"/desk/media/{v['id']}", {"approve": True})
    video_site["answer"] = ("video_closed", "")
    await checks.links()
    assert (await p.get(path))["items"][0]["status"] == "shown"  # looked at less than a week ago
    await sql("update app.media set checked_at = now() - interval '8 days' where id = %(m)s returning id", m=v["id"])
    video_site["answer"] = None
    await checks.links()
    assert (await p.get(path))["items"][0]["status"] == "shown"  # no answer is no reason to take it down
    video_site["answer"] = ("video_closed", "")
    await checks.links()
    m = (await p.get(path))["items"][0]
    assert m["status"] == "broken" and "embedding" in m["broken"]
    assert any("does not play" in n["title"] for n in await sql("select title from app.notifications where user_id = %(u)s", u=p.id))
    assert (await a.call("POST", f"/desk/media/{v['id']}", {"approve": True})).status_code == 409
    assert (await p.call("POST", f"{path}/{v['id']}/again")).status_code == 409
    assert (await (await sign_up()).call("POST", f"{path}/{v['id']}/again")).status_code == 404
    video_site["answer"] = (None, "")
    await p.post(f"{path}/{v['id']}/again")
    await checks.due()
    m = await desk(a, v["id"])
    assert m["status"] == "waiting" and m["warnings"] == []  # a person looks again


async def test_the_same_video_from_two_merchants_is_noticed():
    p, q, a = await sign_up(), await sign_up(), await staff("content_editor", "reviewer")
    link = {"url": "https://youtu.be/aaaaaaaaaa3", "about": "Our workshop", "rights": True}
    await p.post(f"/organisations/{await organisation(p)}/media/video", link)
    v = await q.post(f"/organisations/{await organisation(q)}/media/video", link)
    assert codes(await desk(a, v["id"])) == ["copy"]


@pytest.mark.parametrize("code,want", [(200, None), (404, "video_gone"), (400, "video_gone"), (401, "video_closed"), (403, "later"), (500, "later"), (429, "later")])
async def test_the_answers_of_the_video_sites(monkeypatch, code, want):
    asked = []

    def answer(request):
        asked.append(request.url)
        return httpx.Response(code, json={"title": "Bread", "description": None})
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
    if want == "later":
        with pytest.raises(checks.TryLater):
            await real_ask("youtube", "aaaaaaaaaa4")
    else:
        assert await real_ask("vimeo", "123456789?h=abcdef1234") == (want, "Bread\n" if code == 200 else "")
        assert asked[0].params["url"] == "https://vimeo.com/123456789/abcdef1234"


real_ask = checks.ask_site

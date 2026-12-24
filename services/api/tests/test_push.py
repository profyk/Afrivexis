"""Phone notifications, with a stand-in for Expo. What must never happen: a notice on a phone where its owner signed out, or on somebody else's."""
import re
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from app import jobs, notify, push
from app.config import settings
from app.db import transaction

from .conftest import Person, sign_up, sql, staff


class Phone(Person):
    """A person whose sign-in is a real session, as on a phone."""
    session = ""

    def token(self, **extra):
        return super().token(session_id=self.session, **extra)


async def phone(p, token=None, **more):
    q = Phone(p.id, p.email, p.aal)
    q.session = str(uuid.uuid4())
    await sql("insert into auth.sessions (id, user_id, created_at, updated_at) values (%(s)s, %(u)s, now(), now()) returning id", s=q.session, u=p.id)
    q.push = token or f"ExponentPushToken[{uuid.uuid4().hex}]"
    q.device = await q.put("/me/push", {"token": q.push, "platform": "android", "name": "Test phone", "time_zone": "Africa/Johannesburg", **more})
    await q.patch(f"/me/push/{q.device['id']}", {"quiet": False})  # the tests may run at night
    return q


class Expo:
    """Answers like Expo. `bad` holds what it says about a token, `foreign` the tokens of another app."""
    def __init__(self):
        self.sent, self.calls, self.bad, self.foreign, self.down, self.receipts = [], 0, {}, set(), None, {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        import json
        assert request.headers["authorization"] == "Bearer secret" and request.url.host == "exp.host"
        body = json.loads(request.content)
        if self.down:
            return httpx.Response(self.down, json={"errors": [{"code": "X"}]})
        if request.url.path.endswith("getReceipts"):
            return httpx.Response(200, json={"data": {i: self.receipts[i] for i in body["ids"] if i in self.receipts}})
        self.calls += 1
        if any(m["to"] in self.foreign for m in body):
            return httpx.Response(400, json={"errors": [{"code": "PUSH_TOO_MANY_EXPERIENCE_IDS"}]})
        out = []
        for m in body:
            if e := self.bad.get(m["to"]):
                out.append({"status": "error", "message": "no", "details": {"error": e}})
            else:
                self.sent.append(m)
                out.append({"status": "ok", "id": f"ticket-{uuid.uuid4()}"})
        return httpx.Response(200, json={"data": out})

    def to(self, p):
        return [m for m in self.sent if m["to"] == p.push]


@pytest.fixture
async def expo(monkeypatch):
    e = Expo()
    monkeypatch.setattr(settings(), "expo_access_token", "secret")
    monkeypatch.setattr(push, "connect", lambda: httpx.AsyncClient(transport=httpx.MockTransport(e)))
    await sql("delete from push_devices returning id")
    await sql("update feature_flags set enabled = true where key = 'push' returning key")
    return e


async def tell(p, title="New tender", category="matches", link="/opportunities/1", **more):
    async with transaction() as db:
        await notify.notify(db, p.id, category, title, "The long text stays in the app.", link, **more)


async def state(p):
    return [r["status"] for r in await sql("select status from push_outbox where user_id = %(u)s order by created_at", u=p.id)]


async def test_the_switch_needs_the_token():
    boss = await staff("super_admin")
    assert (await boss.call("PUT", "/admin/flags/push", {"enabled": True, "reason": "Turn it on"})).json()["error"]["code"] == "not_set_up"
    p = await sign_up()
    assert (await p.call("PUT", "/me/push", {"token": "ExponentPushToken[aaaaaaaaaaaa]", "platform": "ios"})).json()["error"]["code"] == "not_set_up"
    assert await push.send_due() == 0 and await push.receipts() == 0


async def test_a_notice_reaches_the_phone_as_one_short_line(expo):
    p = await phone(await sign_up())
    await tell(p, "New\ntender  " + "x" * 300)
    assert await jobs.JOBS["push"][1]() == 1
    m = expo.to(p)[0]
    assert m["title"] == "New matching opportunities" and m["body"].startswith("New tender x") and len(m["body"]) == 178
    assert "long text" not in str(m) and m["data"]["path"] == "/opportunities/1" and m["badge"] == 1 and m["channelId"] == "alerts"
    assert m["data"]["notice"] == str((await p.get("/me/notifications"))["items"][0]["id"])
    assert await push.send_due() == 0  # once only
    t = (await sql("select ticket_id from push_outbox where user_id = %(u)s", u=p.id))[0]["ticket_id"]
    assert await push.receipts() == 0 and await state(p) == ["sent"]  # too early to ask
    await sql("update push_outbox set next_attempt_at = now() where user_id = %(u)s returning id", u=p.id)
    assert await push.receipts() == 0 and await state(p) == ["sent"]  # Expo does not know yet
    await sql("update push_outbox set next_attempt_at = now() where user_id = %(u)s returning id", u=p.id)
    expo.receipts[t] = {"status": "ok"}
    assert await push.receipts() == 1 and await state(p) == ["delivered"]


async def test_nothing_without_a_phone_and_choices_are_kept(expo):
    q = await sign_up()
    await q.get("/me")
    await tell(q)
    assert await state(q) == []
    p = await phone(await sign_up())
    prefs = await p.get("/me/preferences")
    assert prefs["phones"] == 1 and all(c["push"] for c in prefs["categories"])
    await p.put("/me/preferences", {"categories": [{"category": "matches", "in_app": True, "email": False, "push": False}]})
    await p.put("/me/preferences", {"categories": [{"category": "matches", "in_app": True, "email": True}]})  # a page that knows nothing about phones
    assert not next(c for c in (await p.get("/me/preferences"))["categories"] if c["category"] == "matches")["push"]
    await tell(p)
    assert await state(p) == []
    await p.put("/me/preferences", {"categories": [{"category": "messages", "in_app": False, "email": False, "push": True}, {"category": "account", "in_app": False, "email": False, "push": False}]})
    await tell(p, "Hello", "messages")
    await tell(p, "Your password changed", "account")
    await push.send_due()
    assert [m["channelId"] for m in expo.to(p)] == ["messages", "account"]


async def test_the_same_notice_goes_out_once(expo):
    p = await phone(await sign_up())
    for _ in range(2):
        await tell(p, dedupe="one")
    await push.send_due()
    assert len(expo.to(p)) == 1


@pytest.mark.parametrize("why", ["signed out", "read", "switched off", "flag", "old", "deleted"])
async def test_nothing_is_sent_when_it_should_stop(expo, why):
    p = await phone(await sign_up())
    await tell(p)
    if why == "signed out":
        await p.delete(f"/me/sessions/{p.session}")
    elif why == "read":
        await p.post("/me/notifications/read", {})
    elif why == "switched off":
        await p.put("/me/preferences", {"categories": [{"category": "matches", "in_app": True, "email": True, "push": False}]})
    elif why == "flag":
        await sql("update feature_flags set enabled = false where key = 'push' returning key")
    elif why == "old":
        await sql("update push_outbox set created_at = now() - interval '3 days' where user_id = %(u)s returning id", u=p.id)
    else:
        async with transaction() as db:
            await jobs.delete_account(db, uuid.UUID(p.id))
    await push.send_due()
    assert not expo.to(p) and await state(p) == ([] if why == "deleted" else ["stopped"])


async def test_a_phone_that_changes_hands_leaves_the_first_person_behind(expo):
    a = await phone(await sign_up())
    await tell(a, "Private to A")
    b = await phone(await sign_up(), a.push)
    await tell(a, "Also private")
    await tell(b, "For B")
    await push.send_due()
    assert [m["body"] for m in expo.sent] == ["For B"]
    assert (await a.get("/me/push"))["phones"] == [] and (await b.get("/me/push"))["phones"][0]["current"]


async def test_nobody_touches_the_phone_of_another(expo):
    a, b = await phone(await sign_up()), await phone(await sign_up())
    assert (await b.call("DELETE", f"/me/push/{a.device['id']}")).status_code == 404
    assert (await b.call("PATCH", f"/me/push/{a.device['id']}", {"quiet": True})).status_code == 404
    assert [x["id"] for x in (await b.get("/me/push"))["phones"]] == [b.device["id"]]
    await a.delete(f"/me/push/{a.device['id']}")
    assert (await a.get("/me/push"))["phones"] == []
    assert (await a.call("PUT", "/me/push", {"token": "https://evil.example", "platform": "ios"})).status_code == 422


async def test_registering_again_keeps_the_phone_and_its_choice(expo):
    p = await phone(await sign_up())
    r = await p.put("/me/push", {"token": p.push, "platform": "android", "time_zone": "Mars/Olympus"})
    assert r == {"id": p.device["id"], "quiet": False}
    assert (await sql("select time_zone from push_devices where id = %(i)s", i=r["id"]))[0]["time_zone"] == "Africa/Johannesburg"
    for _ in range(12):
        await p.put("/me/push", {"token": f"ExponentPushToken[{uuid.uuid4().hex}]", "platform": "ios"})
    assert len((await p.get("/me/push"))["phones"]) == 10


async def test_one_bad_token_does_not_hold_up_the_others(expo):
    good, gone, foreign = [await phone(await sign_up()) for _ in range(3)]
    expo.bad[gone.push] = "DeviceNotRegistered"
    expo.foreign.add(foreign.push)
    for p in (good, gone, foreign):
        await tell(p)
    assert await push.send_due() == 1 and len(expo.to(good)) == 1
    assert {str(r["id"]) for r in await sql("select id from push_devices")} == {good.device["id"]}


async def test_trouble_at_expo_is_tried_again_and_shown(expo):
    p = await phone(await sign_up())
    await tell(p)
    expo.down = 503
    assert await push.send_due() == 0 and await state(p) == ["queued"]
    assert await push.send_due() == 0  # waits before the next try
    r = (await sql("select attempts, last_error, next_attempt_at > now() + interval '1 minute' as later from push_outbox where user_id = %(u)s", u=p.id))[0]
    assert r["attempts"] == 1 and "503" in r["last_error"] and r["later"]
    expo.down = 401
    await sql("update push_outbox set next_attempt_at = now(), attempts = 5 where user_id = %(u)s returning id", u=p.id)
    with pytest.raises(RuntimeError, match="access token"):
        await push.send_due()
    assert await state(p) == ["failed"]
    expo.down = None
    expo.bad[p.push] = "InvalidCredentials"
    await tell(p)
    with pytest.raises(RuntimeError, match="keys"):
        await push.send_due()


async def test_a_phone_gets_at_most_so_many_a_day_but_always_the_security_notices(expo):
    p = await phone(await sign_up())
    for n in range(23):
        await tell(p, f"Tender {n}")
    await push.send_due()
    await tell(p, "Tender 24")
    await tell(p, "New sign-in", "account")
    await push.send_due()
    assert len(expo.to(p)) == 21 and expo.to(p)[-1]["body"] == "New sign-in" and (await state(p)).count("limit_reached") == 4


async def test_the_test_button(expo):
    p = await phone(await sign_up())
    await p.post("/me/push/test")
    await push.send_due()
    assert "It works" in expo.to(p)[0]["body"]


def test_nights_are_quiet_where_the_phone_is():
    def at(h, m=0, zone="Africa/Johannesburg"):
        return datetime(2026, 12, 31, h, m, tzinfo=ZoneInfo(zone))
    z = "Africa/Johannesburg"
    assert push.when(at(12), z, True, "matches") == at(12) and push.when(at(7), z, True, "matches") == at(7)
    assert push.when(at(6, 59), z, True, "matches") == at(7)
    assert push.when(at(21), z, True, "matches") == datetime(2027, 1, 1, 7, tzinfo=ZoneInfo(z))
    assert push.when(at(23), z, False, "matches") == at(23) and push.when(at(23), z, True, "account") == at(23)
    assert push.when(at(20, 30), "Africa/Nairobi", True, "matches") == datetime(2027, 1, 1, 7, tzinfo=ZoneInfo("Africa/Nairobi"))


def test_the_app_knows_every_channel_we_send_to():
    code = (Path(__file__).parents[3] / "apps/mobile/lib/phone.ts").read_text()
    assert set(re.findall(r'^\s*\["(\w+)", "', code, re.M)) == {*push.CHANNEL.values(), "alerts"}


def test_an_alert_opens_the_search_it_came_from():
    link = jobs.listing_link({"q": "road works", "category": "tender", "status": "open", "sort": "closing", "buyer": None})
    assert link == "/opportunities?q=road+works&category=tender&sort=newest"

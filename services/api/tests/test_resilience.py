"""What happens when many people come at once, another service is slow, or one record is bad."""
import asyncio
import re
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from redis.exceptions import ConnectionError as RedisDown

from app import context, db, jobs, privacy, ratelimit
from app.batch import Faults, each
from app.config import settings
from app.db import transaction
from app.errors import ApiError
from app.papers import EVERY

from .conftest import organisation, sign_up, sql


# ---------- The database ----------
async def test_waiting_for_another_service_does_not_hold_a_connection(monkeypatch):
    async with transaction() as x:
        await x.become_user(None, False)
        before = db.pool().get_stats()["pool_available"]
        async with x.away():
            assert db.pool().get_stats()["pool_available"] == before + 1
        assert await x.val("select current_user") == "app_user"  # and the rules for this person count again
        async with x.system():
            with pytest.raises(RuntimeError):
                async with x.away():
                    pass


async def test_a_question_that_takes_too_long_is_stopped(monkeypatch):
    monkeypatch.setattr(settings(), "statement_seconds", 1)
    p = await sign_up()
    await p.get("/me")
    real = context.Ctx.limit

    async def slow(self, *a):
        await self.db.val("select pg_sleep(5)")
        return await real(self, *a)
    monkeypatch.setattr(context.Ctx, "limit", slow)
    began = time.monotonic()
    r = await p.call("POST", "/me/export", {})
    assert r.status_code == 503 and r.json()["error"]["code"] == "busy" and r.headers["retry-after"]
    assert time.monotonic() - began < 3


async def test_every_link_that_is_searched_or_deleted_by_has_an_index():
    """PostgreSQL does not make these by itself. A new table without one gets slower with every row."""
    async with transaction() as x:
        assert not await x.all("""select t.relname, a.attname from pg_constraint c join pg_attribute a on a.attrelid = c.conrelid and a.attnum = c.conkey[1] join pg_class t on t.oid = c.conrelid
            where contype = 'f' and connamespace = 'app'::regnamespace and (confdeltype = 'c' or a.attname in ('organisation_id','user_id')) and not exists
            (select 1 from pg_index i where i.indrelid = c.conrelid and i.indkey[0] = c.conkey[1] and (i.indpred is null or pg_get_expr(i.indpred, i.indrelid) = '(' || a.attname || ' IS NOT NULL)')) order by 1""")


# ---------- Request limits ----------
async def test_a_flood_of_new_names_does_not_wipe_the_counts_of_others(monkeypatch):
    monkeypatch.setattr(ratelimit, "MOST", 100)
    for n in range(1000):
        await ratelimit.hit("flood", str(n), 1, 3600)
        if n % 20 == 0 and n < 60:
            await ratelimit.hit("sign", "busy person", 3, 3600)
        assert len(ratelimit._hits) <= 100
        if n == 60:
            with pytest.raises(ApiError):
                await ratelimit.hit("sign", "busy person", 3, 3600)


async def test_limits_go_on_when_redis_is_down(monkeypatch):
    class Down:
        def pipeline(self, **_):
            raise RedisDown("no answer")
    monkeypatch.setattr(settings(), "redis_url", "redis://nowhere")
    monkeypatch.setattr(ratelimit, "_redis", Down())
    await ratelimit.hit("x", "someone", 1, 3600)
    with pytest.raises(ApiError):
        await ratelimit.hit("x", "someone", 1, 3600)


# ---------- Background work ----------
async def test_one_bad_record_does_not_stop_the_others():
    done, faults = [], Faults()

    async def work(_, x):
        if x["id"] == 2:
            raise ValueError("bad record")
        done.append(x["id"])
    assert await each(faults, "thing", [{"id": n} for n in range(5)], work) == 4
    assert done == [0, 1, 3, 4]
    with pytest.raises(RuntimeError, match="1 failed, the rest is done. thing 2: ValueError"):
        faults.report()


@pytest.fixture
async def resend(monkeypatch):
    """Stands in for Resend. `answer` decides per address."""
    await sql("delete from email_outbox returning id")
    monkeypatch.setattr(settings(), "resend_api_key", "re_test")
    sent, answer, real = [], {}, httpx.AsyncClient

    def reply(q):
        to = httpx.Response(200, content=q.content).json()["to"][0]
        sent.append(to)
        return httpx.Response(answer.get(to, 200), json={"id": f"r-{to}"})
    monkeypatch.setattr(jobs.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(reply)))

    async def no_wait(_):
        return None
    monkeypatch.setattr(jobs, "asyncio", type("A", (), {"gather": staticmethod(asyncio.gather), "sleep": staticmethod(no_wait)}))
    return sent, answer


async def queue(*to: str) -> None:
    for e in to:
        await sql("insert into email_outbox (to_email, subject, body_text, category) values (%(e)s, 'Hello', 'Text', 'team') returning id", e=e)


async def state(to: str) -> dict:
    return (await sql("select status, attempts from email_outbox where to_email = %(e)s", e=to))[0]


async def test_without_an_email_service_a_live_system_never_says_sent(resend, monkeypatch):
    sent, _ = resend
    monkeypatch.setattr(settings(), "resend_api_key", "")
    monkeypatch.setattr(settings(), "environment", "production")
    await queue("nobody@example.com")
    assert await jobs.emails() == 0
    assert (await state("nobody@example.com"))["status"] == "queued" and not sent
    row = (await sql("select last_error from email_outbox where to_email = 'nobody@example.com'"))[0]
    assert "No email service" in row["last_error"]


async def test_an_email_that_fails_does_not_stop_the_ones_behind_it(resend):
    sent, answer = resend
    answer["bad@example.com"] = 422
    await queue("bad@example.com", *(f"n{n}@example.com" for n in range(8)))
    assert await jobs.emails() == 8 and len(sent) == 9
    assert await state("bad@example.com") == {"status": "queued", "attempts": 1}
    assert await jobs.emails() == 0 and len(sent) == 9  # the bad one waits before the next try


async def test_when_resend_says_slow_down_nothing_is_lost(resend):
    _, answer = resend
    answer["a@example.com"] = 429
    await queue("a@example.com")
    for _ in range(8):  # more often than an email may fail
        await jobs.emails()
        await sql("update email_outbox set next_attempt_at = now() returning id")
    assert await state("a@example.com") == {"status": "queued", "attempts": 0}
    answer.clear()
    assert await jobs.emails() == 1


async def test_two_workers_never_send_the_same_email(resend):
    sent, _ = resend
    await queue(*(f"w{n}@example.com" for n in range(12)))
    await asyncio.gather(jobs.emails(), jobs.emails())
    assert sorted(sent) == sorted({f"w{n}@example.com" for n in range(12)})


async def test_a_customer_with_a_slow_system_only_waits_for_itself(monkeypatch):
    p = await sign_up()
    slow, quick = await organisation(p), await organisation(p)
    for org, url in ((slow, "https://slow.example.org"), (quick, "https://quick.example.org")):
        e = (await sql("insert into webhook_endpoints (organisation_id, url, secret, events, created_by) values (%(o)s, %(u)s, 's', '{rfq.invited}', %(p)s) returning id", o=org, u=url, p=p.id))[0]["id"]
        for _ in range(3):
            await sql("insert into webhook_deliveries (endpoint_id, event, payload) values (%(e)s, 'rfq.invited', '{}') returning id", e=e)
    at_once, most, calls = {}, {}, []

    async def deliver(d):
        host = d["url"]
        calls.append(host)
        at_once[host] = at_once.get(host, 0) + 1
        most[host] = max(most.get(host, 0), at_once[host])
        await asyncio.sleep(0.01)
        at_once[host] -= 1
        return (None, "No answer within ten seconds") if "slow" in host else (200, None)
    monkeypatch.setattr(jobs, "_deliver", deliver)
    await jobs.webhooks()
    assert len(calls) == 6 and set(most.values()) == {1}
    assert {r["status"] for r in await sql("select d.status from webhook_deliveries d join webhook_endpoints w on w.id = d.endpoint_id where w.organisation_id = %(o)s", o=quick)} == {"delivered"}


async def test_a_deletion_that_fails_does_not_stop_the_next_one(monkeypatch):
    a, b = await sign_up(), await sign_up()
    for p in (a, b):
        await p.get("/me")
        await sql("insert into data_requests (user_id, kind, status, due_at) values (%(u)s, 'deletion', 'scheduled', now() - interval '1 minute') returning id", u=p.id)
    real = privacy.delete_account

    async def one_fails(x, uid):
        if str(uid) == a.id:
            raise ConnectionError("storage is down")
        await real(x, uid)
    monkeypatch.setattr(privacy, "delete_account", one_fails)
    with pytest.raises(RuntimeError, match="1 failed"):
        await privacy.privacy()
    assert [(await sql("select status from users where id = %(u)s", u=p.id))[0]["status"] for p in (a, b)] == ["active", "deleted"]
    await sql("update data_requests set status = 'cancelled' where user_id = %(u)s returning id", u=a.id)


# ---------- Nothing is forgotten ----------
RULES = Path(privacy.__file__).read_text()
KEPT = {
    "user_id": {"admin_cases", "conversation_parties", "invoices", "payment_cards", "staff_profiles", "staff_roles", "subscriptions", "user_consents"},  # tax records, proof of consent, what our own team did, and talks that belong to the other side too. Cards are emptied by payments.leave
    "organisation_id": {"admin_cases", "clarifications", "conversation_parties", "invoices", "metric_observations", "org_bans", "payment_cards", "project_cases", "quotations", "rfq_invitations", "rfqs", "sales_counters", "sponsored_placements", "subscriptions", "user_reports", "verification_cases"},  # shared with a buyer, a seller or our team
}


@pytest.mark.parametrize("column", KEPT)
async def test_every_table_about_someone_is_thought_of_when_they_leave(column):
    """A new table has to be added to app/privacy.py, or here with a reason to keep it."""
    async with transaction() as x:
        tables = {r["t"] for r in await x.all("select table_name as t from information_schema.columns c join information_schema.tables t using (table_schema, table_name) where table_schema = 'app' and column_name = %(c)s and table_type = 'BASE TABLE'", c=column)}
    named = set(re.findall(r"\w+", RULES)) | {p.table for p in EVERY}
    assert tables - named == KEPT[column]


# ---------- Who may see or write to whom ----------
async def test_a_host_can_only_write_to_people_who_came():
    p, guest, stranger = await sign_up(), await sign_up(), await sign_up()
    for x in (guest, stranger):
        await x.get("/me")
    org = await organisation(p, kind="institution", institution_type="chamber", official_url="https://example.org")
    soon = datetime.now(UTC) + timedelta(days=1)
    e = (await p.post("/events", {"organisation_id": org, "title": "Trade day", "kind": "webinar", "description": "Meet", "starts_at": soon.isoformat(), "ends_at": (soon + timedelta(hours=1)).isoformat(), "join_url": "https://example.org/join"}))["id"]
    await sql("update events set status = 'published' where id = %(e)s returning id", e=e)
    await guest.put(f"/events/{e}/registration")
    await sql("update events set starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour' where id = %(e)s returning id", e=e)
    await p.call("POST", f"/events/{e}/attendance", {"attended": [guest.id, stranger.id, str(uuid.uuid4())], "follow_up": "Buy from me"}, ok=200)
    told = await sql("select user_id::text from notifications where body like '%%Buy from me%%'")
    assert [r["user_id"] for r in told] == [guest.id]


async def test_what_a_suspended_organisation_published_disappears(anon):
    """Someone we stop for fraud must not keep an event, a programme, a campaign or an investor page in public."""
    p, guest = await sign_up(), await sign_up()
    await guest.get("/me")
    org = await organisation(p, kind="institution", institution_type="ngo", official_url="https://example.org")
    soon = datetime.now(UTC) + timedelta(days=1)
    e = (await p.post("/events", {"organisation_id": org, "title": "Fair", "kind": "webinar", "description": "Meet", "starts_at": soon.isoformat(), "ends_at": (soon + timedelta(hours=1)).isoformat(), "join_url": "https://example.org/join"}))["id"]
    await sql("update events set status = 'published' where id = %(e)s returning id", e=e)
    g = (await p.post(f"/impact/organisations/{org}/programmes", {"name": "Quick money", "description": "Pay first", "status": "active", "is_public": True}))["id"]
    v = (await sql("insert into investor_profiles (organisation_id, slug, name, kind, about, offers, how_to_apply, audience, published, checked_on, check_expires_on, understood_risks_at, created_by) values (%(o)s, %(s)s, 'Fast Fund', 'fund', 'x', 'x', 'x', 'public', true, current_date, current_date + 100, now(), %(u)s) returning slug", o=org, s=f"fast-{org[:8]}", u=p.id))[0]["slug"]

    async def seen() -> list[bool]:
        return [(await anon.call("GET", f"/events/{e}")).status_code == 200, g in str(await anon.get("/impact/programmes")), (await anon.call("GET", f"/investment/directory/{v}")).status_code == 200]
    assert await seen() == [True, True, True]
    await sql("update organisations set status = 'suspended' where id = %(o)s returning id", o=org)
    assert await seen() == [False, False, False]
    assert (await guest.call("PUT", f"/events/{e}/registration")).status_code == 404

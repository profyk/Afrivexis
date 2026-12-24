import base64
import hashlib
import hmac
import json
import time

import pytest

from app import jobs
from app.config import settings
from app.routers.assistant import write_answer

from .conftest import grant, listing, organisation, sign_up, sql, staff


async def test_partner_api_keys(anon):
    p = await sign_up()
    org = await organisation(p)
    body = {"name": "Site", "scopes": ["opportunities:read"]}
    assert (await p.call("POST", f"/organisations/{org}/api-keys", body)).status_code == 402
    await grant(org, "corporate")
    k = await p.post(f"/organisations/{org}/api-keys", body)
    assert k["key"] not in str(await sql("select * from api_keys"))
    h = {"x-api-key": k["key"]}
    assert (await anon.call("GET", "/api/partner/v1/opportunities")).status_code == 401
    await listing(await staff("researcher"), await staff("reviewer"))
    r = await anon.call("GET", "/api/partner/v1/opportunities", headers=h)
    assert r.status_code == 200 and r.json()["credits"]
    assert (await anon.call("GET", "/api/partner/v1/companies", headers=h)).status_code == 403
    await p.delete(f"/organisations/{org}/api-keys/{k['id']}")
    assert (await anon.call("GET", "/api/partner/v1/opportunities", headers=h)).status_code == 401


@pytest.mark.parametrize("url", ["https://127.0.0.1/x", "https://localhost/x", "https://169.254.169.254/latest", "https://10.0.0.1/", "http://example.com/", "https://user:pw@example.com/", "https://example.com:8443/"])
def test_webhooks_cannot_reach_private_addresses(url):
    with pytest.raises((ValueError, OSError)):
        jobs.safe_address(url)


async def test_resend_events_are_signed_and_handled_once(anon, monkeypatch):
    secret = base64.b64encode(b"k" * 24).decode()
    monkeypatch.setattr(settings(), "resend_webhook_secret", "whsec_" + secret)
    raw = json.dumps({"type": "email.bounced", "data": {"to": ["Gone@example.com"], "bounce": {"type": "Permanent"}}}).encode()

    async def send(mid="m1", stamp=None, tamper=False):
        stamp = str(stamp or int(time.time()))
        sig = base64.b64encode(hmac.new(b"k" * 24, f"{mid}.{stamp}.".encode() + raw, hashlib.sha256).digest()).decode()
        return await anon.http.post("/webhooks/resend", content=raw + (b" " if tamper else b""), headers={"svix-id": mid, "svix-timestamp": stamp, "svix-signature": f"v1,{sig}"})
    assert (await send(tamper=True)).status_code == 401
    assert (await send(stamp=int(time.time()) - 900)).status_code == 401
    assert (await send()).json() == {"ok": True}
    assert (await send()).json()["repeat"]
    assert await sql("select 1 from email_suppressions where email = 'gone@example.com'")
    # First in the queue: one run sends 100 emails, and other tests may have left more than that.
    await sql("insert into email_outbox (to_email, category, subject, body_text, next_attempt_at) values ('gone@example.com', 'account', 's', 'b', now() - interval '1 day') returning id")
    await jobs.emails()
    assert (await sql("select status from email_outbox where to_email = 'gone@example.com'"))[0]["status"] == "suppressed"


async def test_assistant_uses_only_visible_records():
    p = await sign_up()
    r, v = await staff("researcher"), await staff("reviewer")
    assert (await p.post("/assistant/ask", {"question": "Who buys quokka saddles?"}))["outcome"] == "no_evidence"
    await listing(r, title="Quokka saddles draft secret")
    assert (await p.post("/assistant/ask", {"question": "quokka saddles"}))["sources"] == []
    oid = await listing(r, v, title="Quokka saddles for parks")
    a = await p.post("/assistant/ask", {"question": "quokka saddles"})
    assert a["outcome"] == "sources_only" and [s["id"] for s in a["sources"]] == [oid]
    await p.post(f"/assistant/{a['id']}/feedback", {"feedback": "helpful"})
    for _ in range(2):
        await p.post("/assistant/ask", {"question": "quokka"})
    assert (await p.call("POST", "/assistant/ask", {"question": "quokka"})).status_code == 429


async def test_assistant_answer_format(monkeypatch):
    from types import SimpleNamespace as N

    import anthropic
    sent = {}

    class Fake:
        def __init__(self, **_): self.beta = N(messages=self)
        async def __aenter__(self): return self
        async def __aexit__(self, *_): pass
        async def create(self, **kw):
            sent.update(kw)
            return N(stop_reason="end_turn", model="m", usage=None, content=[N(type="text", text="It closes on Friday.", citations=[N(document_index=0, cited_text="Closes Friday")])])
    monkeypatch.setattr(anthropic, "AsyncAnthropic", Fake)
    r = await write_answer("When?", [{"title": "T", "text": "Closes Friday"}], "name: X")
    assert r["parts"][0]["citations"][0]["index"] == 0
    assert "temperature" not in sent and sent["messages"][0]["content"][0]["citations"] == {"enabled": True}


async def test_every_job_runs():
    for name, (_, job) in jobs.JOBS.items():
        if name not in ("country_figures", "imports"):  # these two use the internet
            await job()


async def test_deleting_an_account_removes_personal_details(monkeypatch):
    async def nothing(*_): pass
    monkeypatch.setattr("app.files.delete_sign_in", nothing)
    monkeypatch.setattr("app.files.remove", nothing)
    p = await sign_up("Private Name")
    await p.post("/impact/ideas", {"name": "Secret idea"})
    await p.post("/me/delete", {"when": "now"})
    row = (await sql("select email, display_name, status from users where id = %(u)s", u=p.id))[0]
    assert row == {"email": None, "display_name": "Deleted account", "status": "deleted"}
    assert not await sql("select 1 from business_ideas where user_id = %(u)s", u=p.id)

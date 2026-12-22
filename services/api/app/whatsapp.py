"""WhatsApp alerts through Meta's Cloud API. People link their number by sending us a code, which also proves they asked for it."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

import httpx

from .config import settings
from .db import Db, transaction
from .errors import ApiError

STOP = {"stop", "unsubscribe", "cancel", "end", "opt out"}


def flat(text: str) -> str:
    """Template values may not hold new lines, tabs or long runs of spaces."""
    return re.sub(r"\s+", " ", text).strip()[:300]


async def post(client: httpx.AsyncClient, body: dict[str, Any]) -> str:
    s = settings()
    r = await client.post(f"https://graph.facebook.com/{s.whatsapp_api_version}/{s.whatsapp_phone_id}/messages", headers={"authorization": f"Bearer {s.whatsapp_token}"}, json={"messaging_product": "whatsapp", "recipient_type": "individual", **body})
    r.raise_for_status()
    return r.json()["messages"][0]["id"]


def alert(to: str, title: str, path: str) -> dict[str, Any]:
    """The approved template has one text value and one button to https://<site>/{{1}}."""
    s = settings()
    return {"to": to, "type": "template", "template": {"name": s.whatsapp_template, "language": {"code": s.whatsapp_template_language}, "components": [
        {"type": "body", "parameters": [{"type": "text", "text": flat(title)}]}, {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": path.lstrip("/") or "?"}]}]}}


async def send_due() -> int:
    if not settings().whatsapp_ready:
        return 0
    sent = 0
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(100):
            async with transaction() as db:
                m = await db.one("select * from whatsapp_outbox where status = 'queued' and next_attempt_at <= now() order by next_attempt_at limit 1 for update skip locked")
                if not m:
                    break
                await db.val("select pg_advisory_xact_lock(hashtext('whatsapp_total'))")
                to = await db.val("select phone from whatsapp_links where user_id = %(u)s and linked_at is not null and paused_at is null", u=m["user_id"])
                rules = await db.val("select value from system_settings where key = 'whatsapp_rules'")
                used = await db.one("select count(*) filter (where user_id = %(u)s and sent_at > now() - interval '24 hours') as mine, count(*) as total from whatsapp_outbox where sent_at >= date_trunc('month', now())  or (user_id = %(u)s and sent_at > now() - interval '24 hours')", u=m["user_id"])
                assert used
                state = "stopped" if not to or not await db.val("select enabled from feature_flags where key = 'whatsapp'") else "limit_reached" if used["mine"] >= rules["daily_per_person"] or used["total"] >= rules["monthly_total"] else None
                if state:
                    await db.run("update whatsapp_outbox set status = %(s)s where id = %(i)s", s=state, i=m["id"])
                    continue
                try:
                    pid = await post(client, alert(to, m["title"], m["path"]))
                    await db.run("update whatsapp_outbox set status = 'sent', sent_at = now(), provider_id = %(p)s, attempts = attempts + 1 where id = %(i)s", p=pid, i=m["id"])
                    sent += 1
                except (httpx.HTTPError, KeyError, IndexError) as e:
                    n = m["attempts"] + 1
                    final = n >= 5 or (isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (400, 401, 403, 404))
                    await db.run("update whatsapp_outbox set attempts = %(n)s, last_error = %(e)s, status = %(s)s, next_attempt_at = now() + make_interval(mins => %(m)s) where id = %(i)s", n=n, e=type(e).__name__ + (f" {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else ""), s="failed" if final else "queued", m=2**n, i=m["id"])
    return sent


def check_signature(header: str | None, body: bytes) -> None:
    want = "sha256=" + hmac.new(settings().whatsapp_app_secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, header or ""):
        raise ApiError(401, "bad_signature", "The signature is not valid.")


def code_hash(code: str) -> str:
    return hashlib.sha256(code.upper().encode()).hexdigest()


async def _incoming(db: Db, m: dict[str, Any]) -> str | None:
    """Handles JOIN <code> and STOP. Nothing else people write is stored. Returns a reply, if one is due."""
    phone, text = m.get("from"), str((m.get("text") or m.get("button") or {}).get("body") or (m.get("button") or {}).get("text") or "").strip()
    if not phone:
        return None
    if text.lower() in STOP:
        n = await db.run("update whatsapp_links set paused_at = now() where phone = %(p)s and paused_at is null", p=phone)
        await db.run("update whatsapp_outbox set status = 'stopped' where status = 'queued' and user_id = (select user_id from whatsapp_links where phone = %(p)s)", p=phone)
        return "You will get no more alerts here. Turn them on again from your Afrivexis account." if n else None
    if found := re.fullmatch(r"join\s+([a-z0-9]{8})", text, re.I):
        uid = await db.val("select user_id from whatsapp_links where code_hash = %(h)s and code_expires_at > now() for update", h=code_hash(found[1]))
        if not uid:
            return "This code has expired. Open Afrivexis and start again."
        await db.run("update whatsapp_links set phone = null, linked_at = null where phone = %(p)s and user_id <> %(u)s", p=phone, u=uid)  # the number moved to another account
        await db.run("update whatsapp_links set phone = %(p)s, linked_at = now(), paused_at = null, code_hash = null, code_expires_at = null where user_id = %(u)s", p=phone, u=uid)
        await db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, 'whatsapp', '1', true)", u=uid)
        await db.run("insert into audit_logs (actor_id, actor_kind, action, target_type, target_id) values (%(u)s, 'customer', 'whatsapp.linked', 'user', %(t)s)", u=uid, t=str(uid))
        return "Your number is linked to Afrivexis. We never ask for money or passwords here. Reply STOP at any time."
    return None


async def receive(raw: bytes) -> None:
    event = json.loads(raw)
    replies = []
    for change in (c for e in event.get("entry", []) for c in e.get("changes", []) if c.get("field") == "messages"):
        value = change.get("value", {})
        if str((value.get("metadata") or {}).get("phone_number_id")) != settings().whatsapp_phone_id:
            continue
        async with transaction() as db:
            for s in value.get("statuses", []):
                if s.get("status") in ("delivered", "read", "failed"):
                    # Meta can send these out of order, so a message never moves backwards.
                    await db.run("""update whatsapp_outbox set status = %(s)s, last_error = %(e)s where provider_id = %(p)s and (status = 'sent' or (status = 'delivered' and %(s)s = 'read'))""", s=s["status"], e=str((s.get("errors") or [{}])[0].get("code") or "") or None, p=s.get("id"))
            for m in value.get("messages", []):
                if m.get("id") and await db.run("insert into webhook_events (provider, event_id, kind) values ('whatsapp', %(i)s, 'message') on conflict do nothing", i=m["id"]) and (reply := await _incoming(db, m)):
                    replies.append((m["from"], reply))
    if replies and settings().whatsapp_ready:
        async with httpx.AsyncClient(timeout=10) as client:
            for to, text in replies:
                try:  # inside the 24-hour window that the person's own message opened
                    await post(client, {"to": to, "type": "text", "text": {"preview_url": False, "body": text}})
                except (httpx.HTTPError, KeyError, IndexError):
                    continue

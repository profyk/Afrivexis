"""Notifications on the phone, through Expo's push service, which hands them to Google and Apple.

A phone gets one short line, because a locked screen can show it to anyone. The rest is read in the app."""
from __future__ import annotations

import logging
import re
from collections import Counter
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx

from .config import settings
from .db import Db, transaction

log = logging.getLogger("afrivexis.push")
HOST = "https://exp.host/--/api/v2/push"
NIGHT, MORNING = time(21), time(7)
# The Android channels that the app makes in lib/phone.ts. Android drops a message for a channel it does not know.
CHANNEL = {"messages": "messages", "connections": "messages", "support": "messages", "account": "account"}
OUR_FAULT = {"InvalidCredentials", "MismatchSenderId", "UNAUTHORIZED"}


def when(now: datetime, zone: str, quiet: bool, category: str) -> datetime:
    """Now, or seven in the morning where the phone is."""
    if not quiet or category == "account":
        return now
    here = now.astimezone(ZoneInfo(zone))
    if MORNING <= here.time() < NIGHT:
        return now
    return datetime.combine(here.date() + timedelta(days=here.time() >= NIGHT), MORNING, here.tzinfo)


async def queue(db: Db, user_id: UUID, category: str, title: str, path: str | None, notice: UUID | None) -> None:
    for d in await db.all("select id, time_zone, quiet, now() as now from push_devices where user_id = %(u)s and exists (select 1 from feature_flags where key = 'push' and (enabled or staff_preview))", u=user_id):
        await db.insert("push_outbox", device_id=d["id"], user_id=user_id, notification_id=notice, category=category, title=title, path=path or "/account/notifications", next_attempt_at=when(d["now"], d["time_zone"], d["quiet"], category))


def message(m: dict[str, Any]) -> dict[str, Any]:
    from .notify import CATEGORIES  # notify also needs this file
    text = re.sub(r"\s+", " ", m["title"]).strip()
    return {"to": m["token"], "title": CATEGORIES.get(m["category"], "Afrivexis"), "body": text if len(text) <= 178 else text[:177] + "…", "data": {"path": m["path"], "notice": str(m["notification_id"]) if m["notification_id"] else None},
            "sound": "default", "badge": m["unread"], "ttl": 172800, "priority": "high" if m["category"] in CHANNEL else "normal", "channelId": CHANNEL.get(m["category"], "alerts")}


def connect() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=20)


async def post(client: httpx.AsyncClient, path: str, body: Any) -> Any:
    r = await client.post(f"{HOST}/{path}", headers={"authorization": f"Bearer {settings().expo_access_token}", "accept": "application/json"}, json=body)
    r.raise_for_status()
    return r.json()["data"]


async def tickets(client: httpx.AsyncClient, batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One answer for each message. Expo refuses a whole batch when one token is from another app, so then each goes alone."""
    try:
        return await post(client, "send", [message(m) for m in batch])
    except httpx.HTTPStatusError as e:
        if e.response.status_code != 400:
            raise
        if len(batch) == 1:
            return [{"status": "error", "details": {"error": "DeviceNotRegistered"}}]
        return [t for m in batch for t in await tickets(client, [m])]


DUE = """select o.*, d.token, (select count(*) from notifications n where n.user_id = o.user_id and n.read_at is null) as unread,
      (select count(*) from push_outbox x where x.device_id = o.device_id and x.sent_at > now() - interval '24 hours') as today,
      not (u.status in ('active','suspended') and exists (select 1 from auth.sessions s where s.id = d.session_id and s.user_id = o.user_id)
        and exists (select 1 from feature_flags f where f.key = 'push' and (f.enabled or (f.staff_preview and u.account_kind = 'staff')))
        and (o.category = 'account' or coalesce((select p.push from notification_preferences p where p.user_id = o.user_id and p.category = o.category), true))
        and not exists (select 1 from notifications n where n.id = o.notification_id and n.read_at is not null) and o.created_at > now() - interval '2 days') as stop
    from push_outbox o join push_devices d on d.id = o.device_id join users u on u.id = o.user_id
    where o.status = 'queued' and o.next_attempt_at <= now() order by o.next_attempt_at limit 100 for update of o skip locked"""


async def send_due() -> int:
    if not settings().push_ready:
        return 0
    sent, fault = 0, ""
    async with connect() as client:
        for _ in range(50):
            async with transaction() as db:
                rows = await db.all(DUE)
                if not rows:
                    break
                most = (await db.val("select value from system_settings where key = 'push_rules'"))["daily_per_phone"]
                batch, more = [], Counter[UUID]()
                for m in rows:
                    state = "stopped" if m["stop"] else "limit_reached" if m["category"] != "account" and m["today"] + more[m["device_id"]] >= most else None
                    if state:
                        await db.run("update push_outbox set status = %(s)s where id = %(i)s", s=state, i=m["id"])
                    else:
                        more[m["device_id"]] += 1
                        batch.append(m)
                if not batch:
                    continue
                try:
                    answers = await tickets(client, batch)
                    if len(answers) != len(batch):
                        raise ValueError("Expo answered for another number of messages")
                except (httpx.HTTPError, KeyError, TypeError, ValueError) as e:
                    code = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None
                    await _again(db, [m["id"] for m in batch], f"{type(e).__name__} {code or ''}".strip())
                    fault = "Expo refused our access token" if code in (401, 403) else fault
                    break
                for m, t in zip(batch, answers, strict=True):
                    if t["status"] == "ok":
                        await db.run("update push_outbox set status = 'sent', sent_at = now(), ticket_id = %(t)s, attempts = attempts + 1, next_attempt_at = now() + interval '15 minutes' where id = %(i)s", t=t["id"], i=m["id"])
                        sent += 1
                    else:
                        fault = await _refused(db, m, t) or fault
    if fault:
        raise RuntimeError(fault)  # shows on the System health page
    return sent


async def _again(db: Db, ids: list[UUID], error: str) -> None:
    await db.run("""update push_outbox set attempts = attempts + 1, last_error = %(e)s, sent_at = null, status = case when attempts >= 5 then 'failed' else 'queued' end, next_attempt_at = now() + make_interval(mins => (2 ^ (attempts + 1))::int)
        where id = any(%(i)s)""", e=error[:300], i=ids)


async def _refused(db: Db, m: dict[str, Any], answer: dict[str, Any]) -> str:
    error = (answer.get("details") or {}).get("error") or "Unknown"
    if error == "DeviceNotRegistered":  # the app was removed, or notifications were switched off in the phone's settings
        await db.run("delete from push_devices where id = %(d)s", d=m["device_id"])
    elif error == "MessageRateExceeded":
        await _again(db, [m["id"]], error)
    else:
        await db.run("update push_outbox set status = 'failed', last_error = %(e)s where id = %(i)s", e=error[:300], i=m["id"])
    return f"Google or Apple refused our keys ({error})" if error in OUR_FAULT else ""


async def receipts() -> int:
    """Expo says a quarter of an hour later whether Google or Apple took each message, and forgets it after a day."""
    if not settings().push_ready:
        return 0
    n, fault = 0, ""
    async with connect() as client, transaction() as db:
        rows = {m["ticket_id"]: m for m in await db.all("select id, device_id, ticket_id from push_outbox where status = 'sent' and next_attempt_at <= now() and sent_at > now() - interval '23 hours' order by next_attempt_at limit 1000 for update skip locked")}
        if not rows:
            return 0
        found = await post(client, "getReceipts", {"ids": list(rows)})
        for ticket, m in rows.items():
            if not (r := found.get(ticket)):
                await db.run("update push_outbox set next_attempt_at = now() + interval '30 minutes' where id = %(i)s", i=m["id"])
            elif r["status"] == "ok":
                await db.run("update push_outbox set status = 'delivered' where id = %(i)s", i=m["id"])
                n += 1
            else:
                fault = await _refused(db, m, r) or fault
    if fault:
        raise RuntimeError(fault)
    return n

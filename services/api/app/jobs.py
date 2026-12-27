"""Background work. Each job is safe to repeat, and an advisory lock stops two workers overlapping."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import socket
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx

from . import checks, feed, feed_personal, files, invoices, mail, match_notices, mux, payments, push, whatsapp
from .batch import Faults, each
from .config import settings
from .db import Db, transaction
from .importers import IMPORTERS, country_figures, run_import
from .notify import notify, notify_org
from .privacy import privacy
from .projects import follow_up
from .publishing import scheduled
from .reminders import reminders
from .search import CARD, OppFilters, where

log = logging.getLogger("afrivexis.jobs")


# ---------- Email ----------
async def send_email(client: httpx.AsyncClient, row: dict[str, Any], brand: dict[str, Any], attached: dict[str, str] | None = None) -> str:
    if not settings().resend_api_key:
        if settings().is_live:  # never call an email sent that nobody got. Staff can send it again from the email list
            raise RuntimeError("No email service is connected, so nothing was sent")
        log.info("email not sent (no RESEND_API_KEY): %s", row["template"] or row["category"])
        return "local"
    r = await client.post("https://api.resend.com/emails", headers={"authorization": f"Bearer {settings().resend_api_key}", "idempotency-key": str(row["id"])}, json={
        "from": mail.sender(row, brand), "to": [row["to_email"]], "subject": row["subject"], "text": mail.plain(row, brand), "html": mail.render(row, brand), **({"reply_to": row.get("reply_to") or brand["reply_to"]} if row.get("reply_to") or brand["reply_to"] else {}), **({"attachments": [attached]} if attached else {})})
    r.raise_for_status()
    return r.json()["id"]


AT_ONCE = 5  # Resend takes ten requests a second for the whole team, see https://resend.com/docs/api-reference/rate-limit


async def _claim(db: Db) -> list[dict[str, Any]]:
    """Takes the next few and sets them aside for ten minutes. If the worker stops halfway they are tried again, and Resend knows the number of each email, so nobody gets it twice."""
    return await db.all("""update email_outbox set attempts = attempts + 1, next_attempt_at = now() + interval '10 minutes'
        where id in (select id from email_outbox where status = 'queued' and next_attempt_at <= now() order by next_attempt_at limit %(n)s for update skip locked) returning *""", n=AT_ONCE)


async def _send_one(client: httpx.AsyncClient, row: dict[str, Any], brand: dict[str, Any]) -> tuple[str, str | None]:
    """What happened (sent, suppressed, later or failed), and the number from Resend or the reason. No database connection is held while we wait."""
    try:
        attached = None
        async with transaction() as db:
            if await db.val("select 1 from email_suppressions where email = lower(%(e)s)", e=row["to_email"]):
                return "suppressed", None
            if row["invoice_id"] or row["sales_invoice_id"]:
                attached = await invoices.attachment(db, row["invoice_id"], row["sales_invoice_id"])
        return "sent", await send_email(client, row, brand, attached)
    except httpx.HTTPStatusError as e:
        return "later" if e.response.status_code == 429 else "failed", str(e)
    except Exception as e:  # noqa: BLE001 - one email that can't be made must never stop the ones behind it
        return "failed", f"{type(e).__name__}: {e}"


async def emails() -> int:
    sent = 0
    async with transaction() as db:
        brand = await mail.brand(db)
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(200):
            async with transaction() as db:
                rows = await _claim(db)
            if not rows:
                break
            started = time.monotonic()
            results = await asyncio.gather(*(_send_one(client, r, brand) for r in rows))
            async with transaction() as db:
                for row, (what, note) in zip(rows, results, strict=True):
                    if what == "sent":
                        await db.run("update email_outbox set status = 'sent', sent_at = now(), provider_id = %(p)s where id = %(i)s", p=note, i=row["id"])
                        sent += 1
                    elif what == "suppressed":
                        await db.run("update email_outbox set status = 'suppressed' where id = %(i)s", i=row["id"])
                    elif what == "later":  # we were too fast or used up the day, so this does not count as a try
                        await db.run("update email_outbox set attempts = attempts - 1, last_error = %(e)s, next_attempt_at = now() + interval '2 minutes' where id = %(i)s", e=(note or "")[:300], i=row["id"])
                    else:
                        n = row["attempts"]
                        await db.run("update email_outbox set last_error = %(e)s, status = %(s)s, next_attempt_at = now() + make_interval(mins => %(m)s) where id = %(i)s", e=(note or "")[:300], s="failed" if n >= 6 else "queued", m=2**n, i=row["id"])
            if any(what == "later" for what, _ in results):
                break
            if settings().resend_api_key:
                await asyncio.sleep(max(0.0, 0.7 - (time.monotonic() - started)))
    return sent


# ---------- Opportunities ----------
async def close_expired() -> int:
    async with transaction() as db:
        await db.val("select set_config('app.note', 'The closing date passed', true)")
        n = await db.run("update opportunities set status = 'closed' where status in ('verified_active','unverified_lead','upcoming') and closes_at <= now()")
        await db.run("update rfqs set status = 'closed' where status = 'open' and closes_at <= now()")
        return n


async def alerts() -> int:
    made = 0
    async with transaction() as db:
        due = await db.all("""select s.*, u.status as user_status from saved_searches s join users u on u.id = s.user_id where u.status = 'active' and
            ((s.frequency = 'instant' and app.instant_alerts(s.user_id, s.organisation_id)) or (s.frequency in ('daily','instant') and s.last_run_at < now() - interval '23 hours') or (s.frequency = 'weekly' and s.last_run_at < now() - interval '167 hours'))""")
    async def look(db: Db, s: dict[str, Any]) -> None:
        nonlocal made
        now = await db.val("select now()")
        sql, tail = listing_since(OppFilters(**{**s["filters"], "status": "open", "sort": "newest"}))
        found = await db.page(sql, 1, 10, **tail, since=s["last_run_at"], now=now)
        if found["total"]:
            lines = "\n".join(f"• {r['title']} ({r['buyer_name']})" for r in found["items"])
            more = f"\nand {found['total'] - 10} more" if found["total"] > 10 else ""
            await notify(db, s["user_id"], "matches", f"{found['total']} new for “{s['name']}”", lines + more, listing_link(s["filters"]), f"search:{s['id']}:{now.isoformat()}")
            made += 1
        await db.run("update saved_searches set last_run_at = %(n)s where id = %(i)s", n=now, i=s["id"])
    faults = Faults()
    await each(faults, "saved search", due, look)
    faults.report()
    return made


def listing_link(filters: dict[str, Any]) -> str:
    """The same search, newest first, on the website and in the app."""
    return "/opportunities?" + urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in filters.items() if v not in (None, "", False) and k not in ("sort", "page", "size") and (k, v) != ("status", "open")} | {"sort": "newest"})


def listing_since(f: OppFilters) -> tuple[str, dict[str, Any]]:
    cond, params = where(f)
    return f"select {CARD}, count(*) over() as total_ from app.opportunities o join app.data_sources s on s.id = o.source_id where {cond} and o.first_published_at > %(since)s and o.first_published_at <= %(now)s order by o.first_published_at desc", params  # noqa: S608


NEWS = """select t.*, (select string_agg(m.body, E'\n\n' order by m.id) from support_messages m where m.ticket_id = t.id and m.side = 'staff' and not m.internal and m.created_at > greatest(t.customer_read_at, coalesce(t.customer_told_at, 'epoch'))) as news,
    (select split_part(u.display_name, ' ', 1) from support_messages m join users u on u.id = m.author_id where m.ticket_id = t.id and m.side = 'staff' and not m.internal order by m.id desc limit 1) as agent
    from support_tickets t where t.last_staff_at < now() - interval '2 minutes' and t.last_staff_at > greatest(t.customer_read_at, coalesce(t.customer_told_at, 'epoch'))"""


async def support_desk() -> int:
    """Emails an answer only when the person has not read it in the chat, and tidies up questions nobody comes back to."""
    async with transaction() as db:
        brand = await mail.brand(db)
        waiting = await db.all(NEWS + " limit 200")
        quiet = await db.all("select id from support_tickets where status = 'waiting' and updated_at < now() - interval '14 days' limit 200")

    async def answered(db: Db, x: dict[str, Any]) -> None:
        t = await db.one(NEWS + " and t.id = %(i)s for update of t skip locked", i=x["id"])  # they may have read it by now
        if not t:
            return
        await db.run("update support_tickets set customer_told_at = now() where id = %(i)s", i=t["id"])
        if t["news"]:
            await mail.send_template(db, "ticket_reply", t["email"], {"name": t["name"], "ref": t["ref"], "subject": t["subject"], "agent": t["agent"] or brand["support_name"], "team": brand["support_name"], "message": t["news"]}, link=await mail.ticket_link(db, t), user_id=t["user_id"], stream="support")

    async def solved(db: Db, x: dict[str, Any]) -> None:
        if t := await db.one("update support_tickets set status = 'solved', solved_at = now() where id = %(i)s and status = 'waiting' returning *", i=x["id"]):
            await mail.send_template(db, "ticket_solved", t["email"], t, link=await mail.ticket_link(db, t), user_id=t["user_id"], stream="support")
    faults = Faults()
    n = await each(faults, "answer", waiting, answered)
    await each(faults, "question", quiet, solved)
    async with transaction() as db:
        await db.run("update support_tickets set status = 'closed' where status = 'solved' and solved_at < now() - interval '7 days'")
        await db.run("delete from support_tickets where status = 'closed' and updated_at < now() - interval '24 months'")
        await db.run("update staff_invitations set status = 'expired' where status = 'open' and expires_at < now()")
        await db.run("delete from staff_invitations where status in ('declined','cancelled','expired') and created_at < now() - interval '90 days'")
    faults.report()
    return n


async def expire_verification() -> int:
    async with transaction() as db:
        rows = await db.all("update verification_cases set status = 'expired' where status = 'approved' and expires_on < current_date returning organisation_id")
        for org in {r["organisation_id"] for r in rows}:
            await refresh_level(db, org)
            await notify_org(db, org, "docs.manage", "verification", "A verification check has expired", "Ask for a new check to keep your level.", f"/orgs/{org}/verification")
        return len(rows)


async def refresh_level(db: Db, org: UUID) -> None:
    await db.run("""update organisations o set (verification_level, verified_on, verification_expires_on) =
        (select coalesce(max(level), 0), max(decided_at)::date, min(expires_on) from verification_cases where organisation_id = o.id and status = 'approved' and expires_on >= current_date) where id = %(o)s""", o=org)


async def imports() -> int:
    async with transaction() as db:
        due = await db.all("select code from data_sources where import_enabled and importer = any(%(i)s) and coalesce(greatest(last_success_at, last_failure_at), 'epoch') < now() - interval '6 hours'", i=list(IMPORTERS))
    for s in due:
        result = await run_import(s["code"])
        log.info("import %s: %s", s["code"], result)
    return len(due)


# ---------- Webhooks to customers' own systems ----------
def safe_address(url: str) -> str:
    """Refuses addresses inside a private network, so a webhook cannot be aimed at our own systems."""
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or (u.port or 443) != 443:
        raise ValueError("Use a plain https address")
    ips = {i[4][0] for i in socket.getaddrinfo(u.hostname, 443, type=socket.SOCK_STREAM)}
    if not ips or any(not ipaddress.ip_address(i).is_global for i in ips):
        raise ValueError("This address is not public")
    return sorted(ips)[0]


def sign(secret: str, stamp: int, body: bytes) -> str:
    return hmac.new(secret.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()


async def queue_webhooks(db: Db, event: str, payload: dict[str, Any], org: UUID | None = None) -> None:
    async with db.system():
        await db.run("""insert into webhook_deliveries (endpoint_id, event, payload) select w.id, %(e)s, %(p)s::text::jsonb from webhook_endpoints w join organisations o on o.id = w.organisation_id and o.status = 'active'
            where w.active and %(e)s = any(w.events) and (%(o)s::uuid is null or w.organisation_id = %(o)s)""", e=event, p=json.dumps(payload, default=str), o=org)


async def _deliver(d: dict[str, Any]) -> tuple[int | None, str | None]:
    """The answer code, and what went wrong. The other side has ten seconds in all, and we never read what it sends back."""
    body = json.dumps({"id": str(d["id"]), "event": d["event"], "created_at": d["created_at"].isoformat(), "data": d["payload"]}).encode()
    stamp = int(time.time())
    try:
        async with asyncio.timeout(10):
            ip = await asyncio.to_thread(safe_address, d["url"])
            u = urlsplit(d["url"])
            host = f"[{ip}]" if ":" in ip else ip
            # Connect to the checked address, so the name cannot be pointed elsewhere in between.
            async with httpx.AsyncClient(follow_redirects=False) as c, c.stream("POST", f"https://{host}{u.path or '/'}{'?' + u.query if u.query else ''}", content=body, extensions={"sni_hostname": u.hostname},
                    headers={"host": u.hostname or "", "content-type": "application/json", "afrivexis-signature": f"t={stamp},v1={sign(d['secret'], stamp, body)}"}) as r:
                return r.status_code, None if r.status_code < 300 else f"HTTP {r.status_code}"
    except TimeoutError:
        return None, "No answer within ten seconds"
    except (ValueError, OSError, httpx.HTTPError, httpx.InvalidURL) as e:
        return None, str(e)[:300] or type(e).__name__


async def webhooks() -> int:
    """One for each address at a time, so a customer whose system is slow only waits for itself. Taken ones are set aside for ten minutes, in case the worker stops."""
    n = 0
    for _ in range(50):
        async with transaction() as db:
            due = await db.all("""with next as (select distinct on (d.endpoint_id) d.id, d.next_attempt_at from webhook_deliveries d join webhook_endpoints w on w.id = d.endpoint_id and w.active where d.status = 'queued' and d.next_attempt_at <= now() order by d.endpoint_id, d.next_attempt_at)
                update webhook_deliveries d set attempts = d.attempts + 1, next_attempt_at = now() + interval '10 minutes' from webhook_endpoints w where w.id = d.endpoint_id and d.id in (select id from next order by next_attempt_at limit 10) returning d.*, w.url, w.secret""")
        if not due:
            break
        results = await asyncio.gather(*(_deliver(d) for d in due))
        async with transaction() as db:
            for d, (code, err) in zip(due, results, strict=True):
                a = d["attempts"]
                await db.run("update webhook_deliveries set status = %(s)s, last_error = %(e)s, response_code = %(c)s, next_attempt_at = now() + make_interval(mins => %(m)s) where id = %(i)s",
                             s="delivered" if not err else "failed" if a >= 6 else "queued", e=err, c=code, m=5 * 2**a, i=d["id"])
                await db.run("update webhook_endpoints set failures = case when %(ok)s then 0 else failures + 1 end, active = active and (%(ok)s or failures < 50) where id = %(i)s", ok=not err, i=d["endpoint_id"])
        n += len(due)
    return n


async def announce() -> int:
    """Tells subscribed systems about opportunities published since the last run."""
    async with transaction() as db:
        since = await db.val("select value #>> '{}' from system_settings where key = 'announced_until'") or (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        now = await db.val("select now()")
        for o in await db.all("select id, ref, title, category, buyer_name, country_code, status, closes_at, source_url from opportunities where first_published_at > %(s)s::timestamptz and first_published_at <= %(n)s", s=since, n=now):
            await queue_webhooks(db, "opportunity.published", o)
        await db.run("insert into system_settings (key, value) values ('announced_until', to_jsonb(%(n)s::text)) on conflict (key) do update set value = excluded.value, updated_at = now()", n=now.isoformat())
    return 0


async def empty_trash() -> int:
    """Removes the files of deleted pictures and uploaded videos. A failed attempt stays on the list for the next run."""
    done = 0
    if settings().pictures_enabled:
        async with transaction() as db:
            paths = [r["path"] for r in await db.all("delete from storage_trash where path in (select path from storage_trash where place = 'pictures' order by added_at limit 200 for update skip locked) returning path")]
            await files.remove(paths, settings().media_bucket)
        done += len(paths)
    if settings().videos_enabled:
        async with transaction() as db:  # an upload that never arrived makes room again
            await db.run("delete from media where status = 'processing' and created_at < now() - interval '2 days'")
            waiting = [r["path"] for r in await db.all("select path from storage_trash where place = 'mux' order by added_at limit 20")]
        for upload in waiting:
            await mux.forget(upload)
            async with transaction() as db:
                await db.run("delete from storage_trash where path = %(p)s", p=upload)
            done += 1
    return done


DEVICE = "case when s.user_agent ~* 'okhttp|cfnetwork|expo' then 'app' when s.user_agent ~* 'mobile|android|iphone|ipad' then 'phone' else 'computer' end"  # our phone app, a browser on a phone, a computer


async def counts() -> int:
    """Keeps today's number of active members. A later run on the same day can only add to it."""
    async with transaction() as db:
        return await db.run(f"""insert into daily_numbers (day, key, country_code, n)
            select current_date, k, coalesce(c, ''), count(distinct u) from (
                select 'active' as k, app.user_country(id) as c, id as u from users where account_kind = 'customer' and last_seen_at >= current_date
                union all select 'merchants', app.user_country(u.id), u.id from users u where u.account_kind = 'customer' and u.last_seen_at >= current_date and exists (select 1 from organisation_members m where m.user_id = u.id and m.status = 'active')
                union all select case {DEVICE} when 'app' then 'app' else 'web' end, app.user_country(u.id), u.id from auth.sessions s join users u on u.id = s.user_id and u.account_kind = 'customer' where coalesce(s.refreshed_at at time zone 'utc', s.updated_at, s.created_at) >= current_date
                union all select d.platform, app.user_country(u.id), u.id from push_devices d join users u on u.id = d.user_id and u.account_kind = 'customer' where d.last_seen_at >= current_date) x group by 2, 3
            on conflict (key, day, country_code) do update set n = greatest(daily_numbers.n, excluded.n)""")  # noqa: S608


JOBS: dict[str, tuple[int, Callable[[], Awaitable[int]]]] = {  # name -> (seconds between runs, job)
    "emails": (15, emails), "whatsapp": (15, whatsapp.send_due), "push": (10, push.send_due), "push_receipts": (300, push.receipts), "publish_scheduled": (30, scheduled), "close_expired": (60, close_expired), "alerts": (300, alerts), "announce": (60, announce), "webhooks": (20, webhooks), "support_desk": (60, support_desk),
    "counts": (1800, counts), "reminders": (3600, reminders), "projects": (3600, follow_up), "expire_verification": (3600, expire_verification), "imports": (900, imports), "country_figures": (86400, country_figures.update), "privacy": (3600, privacy), "storage_trash": (60, empty_trash), "media_checks": (60, checks.due), "invoices": (3600, invoices.bill_plans), "payments": (60, payments.run), "late_plans": (3600, payments.late), "video_links": (3600, checks.links), "feed_offers": (60, feed.notice_offers), "followers": (900, feed.tell_followers), "feed_matches": (300, feed_personal.tell_matches), "business_matches": (300, match_notices.tell),
}

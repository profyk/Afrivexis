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

from . import checks, files, invoices, mail, mux, payments, push, whatsapp
from .config import settings
from .context import write_audit
from .db import Db, transaction
from .importers import IMPORTERS, country_figures, run_import
from .notify import notify, notify_org
from .papers import EVERY
from .projects import follow_up
from .publishing import scheduled
from .search import CARD, OppFilters, where

log = logging.getLogger("afrivexis.jobs")


# ---------- Email ----------
async def send_email(client: httpx.AsyncClient, row: dict[str, Any], brand: dict[str, Any], attached: dict[str, str] | None = None) -> str:
    if not settings().resend_api_key:
        log.info("email not sent (no RESEND_API_KEY): %s", row["template"] or row["category"])
        return "local"
    r = await client.post("https://api.resend.com/emails", headers={"authorization": f"Bearer {settings().resend_api_key}", "idempotency-key": str(row["id"])}, json={
        "from": mail.sender(row, brand), "to": [row["to_email"]], "subject": row["subject"], "text": mail.plain(row, brand), "html": mail.render(row, brand), **({"reply_to": row.get("reply_to") or brand["reply_to"]} if row.get("reply_to") or brand["reply_to"] else {}), **({"attachments": [attached]} if attached else {})})
    r.raise_for_status()
    return r.json()["id"]


async def emails() -> int:
    sent = 0
    async with transaction() as db:
        brand = await mail.brand(db)
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(100):
            async with transaction() as db:
                row = await db.one("select * from email_outbox where status = 'queued' and next_attempt_at <= now() order by next_attempt_at limit 1 for update skip locked")
                if not row:
                    break
                if await db.val("select 1 from email_suppressions where email = lower(%(e)s)", e=row["to_email"]):
                    await db.run("update email_outbox set status = 'suppressed' where id = %(i)s", i=row["id"])
                    continue
                try:
                    pid = await send_email(client, row, brand, await invoices.attachment(db, row["invoice_id"], row["sales_invoice_id"]) if row["invoice_id"] or row["sales_invoice_id"] else None)
                    await db.run("update email_outbox set status = 'sent', sent_at = now(), provider_id = %(p)s, attempts = attempts + 1 where id = %(i)s", p=pid, i=row["id"])
                    sent += 1
                except (httpx.HTTPError, KeyError, ValueError) as e:
                    n = row["attempts"] + 1
                    await db.run("update email_outbox set attempts = %(n)s, last_error = %(e)s, status = %(s)s, next_attempt_at = now() + make_interval(mins => %(m)s) where id = %(i)s",
                                 n=n, e=str(e)[:300], s="failed" if n >= 6 else "queued", m=2**n, i=row["id"])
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
    for s in due:
        async with transaction() as db:
            now = await db.val("select now()")
            sql, tail = listing_since(OppFilters(**{**s["filters"], "status": "open", "sort": "newest"}))
            found = await db.page(sql, 1, 10, **tail, since=s["last_run_at"], now=now)
            if found["total"]:
                lines = "\n".join(f"• {r['title']} ({r['buyer_name']})" for r in found["items"])
                more = f"\nand {found['total'] - 10} more" if found["total"] > 10 else ""
                await notify(db, s["user_id"], "matches", f"{found['total']} new for “{s['name']}”", lines + more, listing_link(s["filters"]), f"search:{s['id']}:{now.isoformat()}")
                made += 1
            await db.run("update saved_searches set last_run_at = %(n)s where id = %(i)s", n=now, i=s["id"])
    return made


def listing_link(filters: dict[str, Any]) -> str:
    """The same search, newest first, on the website and in the app."""
    return "/opportunities?" + urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in filters.items() if v not in (None, "", False) and k not in ("sort", "page", "size") and (k, v) != ("status", "open")} | {"sort": "newest"})


def listing_since(f: OppFilters) -> tuple[str, dict[str, Any]]:
    cond, params = where(f)
    return f"select {CARD}, count(*) over() as total_ from app.opportunities o join app.data_sources s on s.id = o.source_id where {cond} and o.first_published_at > %(since)s and o.first_published_at <= %(now)s order by o.first_published_at desc", params  # noqa: S608


async def reminders() -> int:
    n = 0
    async with transaction() as db:
        for r in await db.all("""select sv.user_id, o.id, o.title, o.closes_at, o.ref, case when o.closes_at < now() + interval '2 days' then 2 else 7 end as days from saved_opportunities sv join opportunities o on o.id = sv.opportunity_id
            where sv.remind and sv.stage in ('saved','preparing') and o.status in ('verified_active','unverified_lead','upcoming') and o.closes_at between now() and now() + interval '7 days'"""):
            await notify(db, r["user_id"], "deadlines", f"Closes within {r['days']} days: {r['title'][:120]}", "Check the date on the original notice before you submit.", f"/opportunities/{r['id']}", f"due:{r['id']}:{r['days']}:{r['closes_at'].date()}")
            n += 1
        for c in await db.all("""select c.*, case when valid_until <= current_date then 0 when valid_until <= current_date + 14 then 14 else 45 end as step from compliance_items c join organisations o on o.id = c.organisation_id and o.status = 'active'
            where valid_until between current_date - 1 and current_date + 45"""):
            text = "has expired" if c["step"] == 0 else f"expires on {c['valid_until']:%d %B %Y}"
            await notify_org(db, c["organisation_id"], "docs.manage", "deadlines", f"{c['name']} {text}", "Renew it before your next bid.", f"/orgs/{c['organisation_id']}/compliance", f"comp:{c['id']}:{c['valid_until']}:{c['step']}")
            n += 1
        for e in await db.all("select e.id, e.title, r.user_id, e.starts_at from events e join event_registrations r on r.event_id = e.id and r.status = 'registered' where e.status = 'published' and e.starts_at between now() and now() + interval '24 hours'"):
            await notify(db, e["user_id"], "events", f"Tomorrow: {e['title']}", link=f"/events/{e['id']}", dedupe=f"event:{e['id']}:{e['starts_at'].isoformat()}")
            n += 1
        for c in await db.all("select id, title, owner_user, coalesce(case when status = 'done' then renews_on end, due_on) as due from compliance_register where owner_user is not null and status <> 'not_applicable' and coalesce(case when status = 'done' then renews_on end, due_on) between current_date and current_date + case when status = 'done' then 30 else 7 end"):
            await notify(db, c["owner_user"], "team", f"Compliance: {c['title']} is due on {c['due']:%d %B %Y}", link="/admin/compliance", dedupe=f"reg:{c['id']}:{c['due']}")
            n += 1
        # One message per agreement, its countries and each rule, to everyone who keeps the trade rules.
        for r in await db.all("""select distinct s.user_id, d.key, d.name, d.due from (select 'area:' || code as key, name, check_again_on as due from trade_areas where active union all select 'countries:' || m.area_code, 'Countries in ' || a.name, min(m.check_again_on) from trade_area_members m join trade_areas a on a.code = m.area_code and a.active group by m.area_code, a.name
              union all select 'rule:' || id, title, check_again_on from trade_rules where active) d, staff_roles s join role_permissions p on p.role_code = s.role_code and p.permission_code = 'rules.manage' join users u on u.id = s.user_id and u.status = 'active' where s.ended_at is null and d.due <= current_date + 14"""):
            await notify(db, r["user_id"], "team", f"Check a trade rule again by {r['due']:%d %B %Y}: {r['name'][:120]}", "Open the official page and compare it. After that day we stop showing it.", "/admin/trade", f"trade:{r['key']}:{r['due']}")
            n += 1
        # One message per gap, with the first day that one of its facts ends, to everyone who keeps the gaps.
        for r in await db.all("""select distinct s.user_id, g.id, g.title, d.due from (select gap_id, min(check_again_on) as due from gap_facts where check_again_on between current_date and current_date + 14 group by gap_id) d join gaps g on g.id = d.gap_id and g.status = 'published',
              staff_roles s join role_permissions p on p.role_code = s.role_code and p.permission_code = 'gaps.edit' join users u on u.id = s.user_id and u.status = 'active' where s.ended_at is null"""):
            await notify(db, r["user_id"], "team", f"Check a figure again by {r['due']:%d %B %Y}: {r['title'][:120]}", "Open the source and compare it. After that day we stop showing it.", f"/admin/gaps/{r['id']}", f"gap:{r['id']}:{r['due']}")
            n += 1
        for v in await db.all("select id, name, organisation_id, user_id, check_expires_on as due from investor_profiles where check_expires_on between current_date and current_date + 45 union all select c.id, c.title, c.organisation_id, null, c.check_expires_on from investment_cases c where c.check_expires_on between current_date and current_date + 45"):
            title, body, key = f"The check on “{v['name']}” ends on {v['due']:%d %B %Y}", "Ask for a new check so your page stays visible.", f"dd:{v['id']}:{v['due']}"
            if v["organisation_id"]:
                await notify_org(db, v["organisation_id"], "investment.manage", "verification", title, body, "/investment", key)
            else:
                await notify(db, v["user_id"], "verification", title, body, "/investment", key)
            n += 1
        rules = await db.val("select value from system_settings where key = 'staff_security'")
        due = await db.val("select count(*) from staff_roles where ended_at is null and role_code <> 'super_admin' and coalesce(reviewed_at, created_at) < now() - make_interval(days => %(d)s)", d=rules["review_days"])
        if due:
            for o in await db.all("select user_id from staff_roles where role_code = 'super_admin' and ended_at is null"):
                await notify(db, o["user_id"], "team", f"{due} staff {'role needs' if due == 1 else 'roles need'} a check", "Keep each role that is still needed and end the others.", "/admin/access", f"access:{datetime.now(UTC):%G-%V}")
                n += 1
        for kind in EVERY:
            n += await kind.ending(db)
        for f in await db.all("select f.id, f.organisation_id, f.name, f.available_until as last from public_produce f where f.available_until between current_date and current_date + 3"):
            await notify_org(db, f["organisation_id"], "company.edit", "deadlines", f"Last days: {f['name'][:120]}", f"Buyers see this until {f['last']:%d %B %Y}. Change the last day if you still have some.", f"/orgs/{f['organisation_id']}/farming", f"harvest:{f['id']}:{f['last']}")
            n += 1
        # Animal diseases spread fast, so the owner says again every month that the animals are healthy.
        for f in await db.all("select f.id, f.organisation_id, f.name, f.healthy_at from public_produce f where f.kind = 'livestock' and f.healthy_at < now() - interval '25 days'"):
            await notify_org(db, f["organisation_id"], "company.edit", "deadlines", f"Are these animals still healthy? {f['name'][:120]}", f"Confirm it before {f['healthy_at'] + timedelta(days=30):%d %B %Y}. After that buyers no longer see the advert.", f"/orgs/{f['organisation_id']}/farming", f"healthy:{f['id']}:{f['healthy_at'].date()}")
            n += 1
        for t in await db.all("select t.id, t.title, t.assigned_to, t.due_on, b.organisation_id, b.id as bid from bid_tasks t join bids b on b.id = t.bid_id where t.done_at is null and t.assigned_to is not null and t.due_on between current_date and current_date + 1 and b.stage in ('deciding','preparing')"):
            await notify(db, t["assigned_to"], "deadlines", f"Bid task due: {t['title']}", link=f"/orgs/{t['organisation_id']}/bids/{t['bid']}", dedupe=f"task:{t['id']}:{t['due_on']}")
            n += 1
        for b in await db.all("""select b.id, b.organisation_id, b.lead_user, o.title from bids b join opportunities o on o.id = b.opportunity_id where b.stage = 'won' and b.lead_user is not null and b.updated_at between now() - interval '60 days' and now() - interval '14 days'
            and not exists (select 1 from results r where r.organisation_id = b.organisation_id and r.opportunity_id = b.opportunity_id) and exists (select 1 from feature_flags where key = 'results' and enabled)"""):
            await notify(db, b["lead_user"], "team", f"How did it go? {b['title'][:120]}", "Record the contract value and any jobs. You choose whether it counts in our public totals.", f"/orgs/{b['organisation_id']}/results", f"result:{b['id']}", email=False)
            n += 1
    return n


async def support_desk() -> int:
    """Emails an answer only when the person has not read it in the chat, and tidies up questions nobody comes back to."""
    async with transaction() as db:
        brand = await mail.brand(db)
        rows = await db.all("""select t.*, (select string_agg(m.body, E'\n\n' order by m.id) from support_messages m where m.ticket_id = t.id and m.side = 'staff' and not m.internal and m.created_at > greatest(t.customer_read_at, coalesce(t.customer_told_at, 'epoch'))) as news,
            (select split_part(u.display_name, ' ', 1) from support_messages m join users u on u.id = m.author_id where m.ticket_id = t.id and m.side = 'staff' and not m.internal order by m.id desc limit 1) as agent
            from support_tickets t where t.last_staff_at < now() - interval '2 minutes' and t.last_staff_at > greatest(t.customer_read_at, coalesce(t.customer_told_at, 'epoch')) limit 200 for update of t skip locked""")
        for t in rows:
            await db.run("update support_tickets set customer_told_at = now() where id = %(i)s", i=t["id"])
            if t["news"]:
                await mail.send_template(db, "ticket_reply", t["email"], {"name": t["name"], "ref": t["ref"], "subject": t["subject"], "agent": t["agent"] or brand["support_name"], "team": brand["support_name"], "message": t["news"]}, link=await mail.ticket_link(db, t), user_id=t["user_id"], stream="support")
        for t in await db.all("update support_tickets set status = 'solved', solved_at = now() where status = 'waiting' and updated_at < now() - interval '14 days' returning *"):
            await mail.send_template(db, "ticket_solved", t["email"], t, link=await mail.ticket_link(db, t), user_id=t["user_id"], stream="support")
        await db.run("update support_tickets set status = 'closed' where status = 'solved' and solved_at < now() - interval '7 days'")
        await db.run("delete from support_tickets where status = 'closed' and updated_at < now() - interval '24 months'")
        await db.run("update staff_invitations set status = 'expired' where status = 'open' and expires_at < now()")
        await db.run("delete from staff_invitations where status in ('declined','cancelled','expired') and created_at < now() - interval '90 days'")
        return len(rows)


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


# ---------- Privacy ----------
async def delete_account(db: Db, uid: UUID) -> None:
    """Removes personal details. Shared records keep an account number that no longer leads to a name."""
    paths = [r["path"] for r in await db.all("delete from files where user_id = %(u)s returning path", u=uid)]
    paths += [r["path"] for r in await db.all("select p.path from credit_pictures p join credit_reports r on r.id = p.report_id where r.user_id = %(u)s", u=uid)]
    await db.run("update organisation_members set status = 'ended', ended_at = now() where user_id = %(u)s and status = 'active'", u=uid)
    await payments.leave(db, None, uid)
    for sql in ("delete from user_profiles where user_id = %(u)s", "delete from user_sectors where user_id = %(u)s", "delete from notifications where user_id = %(u)s", "delete from notification_preferences where user_id = %(u)s",
                "delete from whatsapp_links where user_id = %(u)s", "delete from whatsapp_outbox where user_id = %(u)s", "delete from push_devices where user_id = %(u)s", "delete from results where user_id = %(u)s", "delete from campaign_people where user_id = %(u)s", "delete from safety_signals where user_id = %(u)s", "delete from saved_opportunities where user_id = %(u)s and organisation_id is null", "delete from saved_searches where user_id = %(u)s and organisation_id is null", "delete from applications where user_id = %(u)s",
                "delete from credit_reports where user_id = %(u)s", "delete from skills_profiles where user_id = %(u)s", "delete from skills_entries where user_id = %(u)s", "delete from business_ideas where user_id = %(u)s", "delete from journey_progress where user_id = %(u)s", "delete from learning_progress where user_id = %(u)s",
                "delete from support_tickets where user_id = %(u)s", "delete from billing_profiles where user_id = %(u)s", "delete from recovery_codes where user_id = %(u)s", "delete from mentor_profiles where user_id = %(u)s", "delete from follows where user_id = %(u)s", "delete from blocks where user_id = %(u)s or blocked_user = %(u)s", "delete from calendar_feeds where user_id = %(u)s",
                "delete from person_connections where %(u)s in (from_user, to_user)", "delete from assistant_queries where user_id = %(u)s", "delete from event_registrations where user_id = %(u)s", "delete from group_members where user_id = %(u)s",
                "delete from cohort_members where user_id = %(u)s", "delete from email_outbox where user_id = %(u)s", "delete from idempotency_keys where user_id = %(u)s", "delete from join_requests where user_id = %(u)s and status = 'open'",
                "update messages set body = '[deleted]', removed_at = now() where sender_id = %(u)s and sender_org is null", "update group_posts set body = '[deleted]', removed_at = now() where user_id = %(u)s"):
        await db.run(sql, u=uid)
    await db.run("update users set email = null, display_name = 'Deleted account', status = 'deleted' where id = %(u)s", u=uid)
    await db.run("update data_requests set status = 'done', completed_at = now() where user_id = %(u)s and kind = 'deletion' and status = 'scheduled'", u=uid)
    await files.remove(paths)
    await files.delete_sign_in(str(uid))


async def privacy() -> int:
    n = 0
    async with transaction() as db:
        people = await db.all("select user_id from data_requests where kind = 'deletion' and organisation_id is null and status = 'scheduled' and due_at <= now()")
        orgs = await db.all("select id from organisations where status = 'closing' and close_after <= now()")
    for p in people:
        async with transaction() as db:
            await write_audit(db, None, None, "account.deleted", target=("user", p["user_id"]))
            await delete_account(db, p["user_id"])
            n += 1
    for o in orgs:
        async with transaction() as db:
            paths = [r["path"] for r in await db.all("delete from files where organisation_id = %(o)s returning path", o=o["id"])]
            await payments.leave(db, o["id"], None)
            await db.run("update organisations set status = 'closed', name = 'Closed organisation', registration_number = null, official_url = null where id = %(o)s", o=o["id"])
            for t in ("farm_produce", "transport_services", "extractives_adverts", *(p.table for p in EVERY), "company_profiles", "stories", "showcases", "media", "company_offerings", "company_certifications", "company_references", "company_sectors", "compliance_items", "results", "bids", "webhook_endpoints", "api_keys", "invitations", "saved_searches", "billing_profiles"):
                await db.run(f"delete from {t} where organisation_id = %(o)s", o=o["id"])  # noqa: S608
            await db.val("select set_config('app.closing_org', %(o)s::text, true)", o=o["id"])
            # A client on Afrivexis keeps its copy of an invoice, because it needs it for its own taxes.
            for t in ("sales_payments", "sales_invoices where (client_org is null or status = 'draft') and", "sales_clients", "sales_details"):
                await db.run(f"delete from {t} {'' if 'where' in t else 'where'} organisation_id = %(o)s", o=o["id"])  # noqa: S608
            await write_audit(db, None, o["id"], "organisation.closed", target=("organisation", o["id"]))
            await files.remove(paths)
            n += 1
    async with transaction() as db:  # retention, see docs/SECURITY.md
        await db.val("select set_config('app.retention_job', 'on', true)")
        for sql in ("delete from audit_logs where created_at < now() - interval '5 years'", "delete from invitations where status <> 'open' and created_at < now() - interval '90 days'", "update invitations set status = 'expired' where status = 'open' and expires_at < now()",
                    "delete from idempotency_keys where created_at < now() - interval '2 days'", "delete from email_outbox where status in ('sent','suppressed') and created_at < now() - interval '90 days'", "delete from contact_messages where status in ('done','spam') and closed_at < now() - interval '24 months'", "delete from whatsapp_outbox where created_at < now() - interval '90 days'", "delete from push_outbox where created_at < now() - interval '30 days'", "delete from push_devices d where last_seen_at < now() - interval '270 days' or not exists (select 1 from auth.sessions s where s.id = d.session_id)", "delete from safety_signals where created_at < now() - interval '12 months'", "delete from refused_media where created_at < now() - interval '24 months'", "delete from webhook_deliveries where created_at < now() - interval '30 days'",
                    "delete from notifications where created_at < now() - interval '12 months'", "delete from assistant_queries where created_at < now() - interval '12 months' and feedback is null",
                    "update support_access set status = 'ended' where status = 'approved' and ends_at < now()", "delete from auth.users u where email_confirmed_at is null and created_at < now() - interval '30 days' and not exists (select 1 from app.users a where a.id = u.id)"):
            await db.run(sql)
    return n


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


async def webhooks() -> int:
    n = 0
    for _ in range(100):
        async with transaction() as db:
            d = await db.one("select d.*, w.url, w.secret from webhook_deliveries d join webhook_endpoints w on w.id = d.endpoint_id where d.status = 'queued' and d.next_attempt_at <= now() and w.active order by d.next_attempt_at limit 1 for update of d skip locked")
            if not d:
                break
            body = json.dumps({"id": str(d["id"]), "event": d["event"], "created_at": d["created_at"].isoformat(), "data": d["payload"]}).encode()
            stamp, code, err = int(time.time()), None, None
            try:
                ip = await asyncio.to_thread(safe_address, d["url"])
                u = urlsplit(d["url"])
                host = f"[{ip}]" if ":" in ip else ip
                # Connect to the checked address, so the name cannot be pointed elsewhere in between.
                async with httpx.AsyncClient(timeout=10, follow_redirects=False) as c:
                    r = await c.post(f"https://{host}{u.path or '/'}{'?' + u.query if u.query else ''}", content=body, extensions={"sni_hostname": u.hostname},
                                     headers={"host": u.hostname or "", "content-type": "application/json", "afrivexis-signature": f"t={stamp},v1={sign(d['secret'], stamp, body)}"})
                code = r.status_code
                if code >= 300:
                    err = f"HTTP {code}"
            except (ValueError, OSError, httpx.HTTPError) as e:
                err = str(e)[:300] or type(e).__name__
            a = d["attempts"] + 1
            await db.run("update webhook_deliveries set status = %(s)s, attempts = %(a)s, last_error = %(e)s, response_code = %(c)s, next_attempt_at = now() + make_interval(mins => %(m)s) where id = %(i)s",
                         s="delivered" if not err else "failed" if a >= 6 else "queued", a=a, e=err, c=code, m=5 * 2**a, i=d["id"])
            await db.run("update webhook_endpoints set failures = case when %(ok)s then 0 else failures + 1 end, active = active and (%(ok)s or failures < 50) where id = %(i)s", ok=not err, i=d["endpoint_id"])
            n += 1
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


JOBS: dict[str, tuple[int, Callable[[], Awaitable[int]]]] = {  # name -> (seconds between runs, job)
    "emails": (15, emails), "whatsapp": (15, whatsapp.send_due), "push": (10, push.send_due), "push_receipts": (300, push.receipts), "publish_scheduled": (30, scheduled), "close_expired": (60, close_expired), "alerts": (300, alerts), "announce": (60, announce), "webhooks": (20, webhooks), "support_desk": (60, support_desk),
    "reminders": (3600, reminders), "projects": (3600, follow_up), "expire_verification": (3600, expire_verification), "imports": (900, imports), "country_figures": (86400, country_figures.update), "privacy": (3600, privacy), "storage_trash": (60, empty_trash), "media_checks": (60, checks.due), "invoices": (3600, invoices.bill_plans), "payments": (60, payments.run), "late_plans": (3600, payments.late), "video_links": (3600, checks.links),
}

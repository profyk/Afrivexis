"""What is deleted, and when: accounts and organisations that asked for it, and records that are older than we promised to keep them. See docs/DATA_GOVERNANCE.md."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from . import files, payments
from .batch import Faults, each
from .context import write_audit
from .db import Db, transaction
from .papers import EVERY


async def delete_account(db: Db, uid: UUID) -> None:
    """Removes personal details. Shared records keep an account number that no longer leads to a name."""
    paths = [r["path"] for r in await db.all("delete from files where user_id = %(u)s returning path", u=uid)]
    paths += [r["path"] for r in await db.all("select p.path from credit_pictures p join credit_reports r on r.id = p.report_id where r.user_id = %(u)s", u=uid)]
    await db.run("update organisation_members set status = 'ended', ended_at = now() where user_id = %(u)s and status = 'active'", u=uid)
    await payments.leave(db, None, uid)
    for sql in ("delete from user_profiles where user_id = %(u)s", "delete from user_sectors where user_id = %(u)s", "delete from notifications where user_id = %(u)s", "delete from notification_preferences where user_id = %(u)s",
                "delete from whatsapp_links where user_id = %(u)s", "delete from whatsapp_outbox where user_id = %(u)s", "delete from push_devices where user_id = %(u)s", "delete from results where user_id = %(u)s", "delete from campaign_people where user_id = %(u)s", "delete from safety_signals where user_id = %(u)s", "delete from saved_opportunities where user_id = %(u)s and organisation_id is null", "delete from saved_searches where user_id = %(u)s and organisation_id is null", "delete from applications where user_id = %(u)s",
                "delete from credit_reports where user_id = %(u)s", "delete from investor_profiles where user_id = %(u)s", "delete from mentor_requests where user_id = %(u)s", "delete from conversation_reads where user_id = %(u)s", "delete from contact_messages where user_id = %(u)s", "delete from push_outbox where user_id = %(u)s", "delete from skills_profiles where user_id = %(u)s", "delete from skills_entries where user_id = %(u)s", "delete from business_ideas where user_id = %(u)s", "delete from journey_progress where user_id = %(u)s", "delete from learning_progress where user_id = %(u)s",
                "delete from support_tickets where user_id = %(u)s", "delete from billing_profiles where user_id = %(u)s", "delete from recovery_codes where user_id = %(u)s", "delete from mentor_profiles where user_id = %(u)s", "delete from follows where user_id = %(u)s", "delete from feed_marks where user_id = %(u)s", "delete from user_topics where user_id = %(u)s", "delete from feed_signals where user_id = %(u)s", "delete from feed_tastes where user_id = %(u)s", "delete from feed_shown where user_id = %(u)s", "delete from feed_queue where user_id = %(u)s", "delete from feed_ready where user_id = %(u)s", "delete from feed_notices where user_id = %(u)s", "delete from blocks where user_id = %(u)s or blocked_user = %(u)s", "delete from calendar_feeds where user_id = %(u)s",
                "delete from person_connections where %(u)s in (from_user, to_user)", "delete from assistant_queries where user_id = %(u)s", "update match_feedback set user_id = null, note = null where user_id = %(u)s", "delete from event_registrations where user_id = %(u)s", "delete from group_members where user_id = %(u)s",
                "delete from cohort_members where user_id = %(u)s", "delete from email_outbox where user_id = %(u)s", "delete from idempotency_keys where user_id = %(u)s", "delete from join_requests where user_id = %(u)s and status = 'open'",
                "update messages set body = '[deleted]', removed_at = now() where sender_id = %(u)s and sender_org is null", "update group_posts set body = '[deleted]', removed_at = now() where user_id = %(u)s"):
        await db.run(sql, u=uid)
    await db.run("update users set email = null, display_name = 'Deleted account', status = 'deleted' where id = %(u)s", u=uid)
    await db.run("update data_requests set status = 'done', completed_at = now() where user_id = %(u)s and kind = 'deletion' and status = 'scheduled'", u=uid)
    await files.remove(paths)
    await files.delete_sign_in(str(uid))


async def close_organisation(db: Db, o: dict[str, Any]) -> None:
    paths = [r["path"] for r in await db.all("delete from files where organisation_id = %(o)s returning path", o=o["id"])]
    await payments.leave(db, o["id"], None)
    await db.run("update organisations set status = 'closed', name = 'Closed organisation', registration_number = null, official_url = null where id = %(o)s", o=o["id"])
    for t in ("farm_produce", "transport_services", "extractives_adverts", *(p.table for p in EVERY), "company_profiles", "stories", "showcases", "media", "company_offerings", "company_certifications", "company_references", "company_sectors", "compliance_items", "results", "bids", "webhook_endpoints", "api_keys", "invitations", "saved_searches", "saved_opportunities", "billing_profiles", "investor_profiles", "investment_cases", "join_requests", "follows", "feed_offers", "feed_index", "business_needs", "business_goals", "match_settings", "match_offers", "match_needs", "match_feedback", "organisation_blocks", "deal_stages"):
        await db.run(f"delete from {t} where organisation_id = %(o)s", o=o["id"])  # noqa: S608
    await db.run("delete from business_matches where %(o)s in (buyer_org, seller_org)", o=o["id"])
    await db.val("select set_config('app.closing_org', %(o)s::text, true)", o=o["id"])
    # A client on Afrivexis keeps its copy of an invoice, because it needs it for its own taxes.
    for t in ("sales_payments", "sales_invoices where (client_org is null or status = 'draft') and", "sales_clients", "sales_details"):
        await db.run(f"delete from {t} {'' if 'where' in t else 'where'} organisation_id = %(o)s", o=o["id"])  # noqa: S608
    await db.run("update events set status = 'cancelled' where organisation_id = %(o)s and status <> 'cancelled' and ends_at > now()", o=o["id"])
    await db.run("update campaigns set status = 'stopped' where organisation_id = %(o)s and status in ('in_review','live')", o=o["id"])
    await db.run("update programmes set status = 'cancelled' where organisation_id = %(o)s and status in ('draft','active')", o=o["id"])
    await write_audit(db, None, o["id"], "organisation.closed", target=("organisation", o["id"]))
    await files.remove(paths)


async def _leave(db: Db, p: dict[str, Any]) -> None:
    await write_audit(db, None, None, "account.deleted", target=("user", p["user_id"]))
    await delete_account(db, p["user_id"])


RETENTION = (
    "delete from audit_logs where created_at < now() - interval '5 years'",
    "delete from invitations where status <> 'open' and created_at < now() - interval '90 days'",
    "update invitations set status = 'expired' where status = 'open' and expires_at < now()",
    "delete from idempotency_keys where created_at < now() - interval '2 days'",
    "delete from email_outbox where status in ('sent','suppressed') and created_at < now() - interval '90 days'",
    "delete from contact_messages where status in ('done','spam') and closed_at < now() - interval '24 months'",
    "delete from whatsapp_outbox where created_at < now() - interval '90 days'",
    "delete from push_outbox where created_at < now() - interval '30 days'",
    "delete from push_devices d where last_seen_at < now() - interval '270 days' or not exists (select 1 from auth.sessions s where s.id = d.session_id)",
    "delete from safety_signals where created_at < now() - interval '12 months'",
    "delete from refused_media where created_at < now() - interval '24 months'",
    "delete from webhook_deliveries where created_at < now() - interval '30 days'",
    # The feed worker does these too. Here they also happen while it is switched off.
    "delete from feed_shown where last_at < now() - interval '30 days'",
    "delete from feed_signals where at < now() - interval '7 days'",
    "delete from feed_ready where made_at < now() - interval '7 days'",
    "delete from notifications where created_at < now() - interval '12 months'",
    "delete from assistant_queries where created_at < now() - interval '12 months' and feedback is null",
    "update support_access set status = 'ended' where status = 'approved' and ends_at < now()",
    "delete from auth.users u where email_confirmed_at is null and created_at < now() - interval '30 days' and not exists (select 1 from app.users a where a.id = u.id)",
)


async def privacy() -> int:
    faults = Faults()
    async with transaction() as db:
        people = await db.all("select user_id from data_requests where kind = 'deletion' and organisation_id is null and status = 'scheduled' and due_at <= now()")
        orgs = await db.all("select id from organisations where status = 'closing' and close_after <= now()")
    n = await each(faults, "account", people, _leave) + await each(faults, "organisation", orgs, close_organisation)
    for sql in RETENTION:
        try:
            async with transaction() as db:
                await db.val("select set_config('app.retention_job', 'on', true)")
                await db.run(sql)
        except Exception as e:  # noqa: BLE001 - the other records are still cleaned up
            faults.add(sql[:60], e)
    faults.report()
    return n

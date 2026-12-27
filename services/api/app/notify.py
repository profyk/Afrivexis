"""In-app notices, emails and phone notifications. People choose per category; security and account notices always go out."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from . import mail, push
from .db import Db

CATEGORIES = {
    "matches": "New matching opportunities",
    "business_matches": "Businesses that fit what you need or offer, once a day at most",
    "deadlines": "Closing dates and expiring documents",
    "opportunity_changes": "Changes to opportunities you saved",
    "rfqs": "Requests for quotation and quotations",
    "projects": "Jobs you won or gave",
    "following": "New posts from merchants you follow, once a day at most",
    "for_you": "New posts that fit you very well, once a day at most",
    "connections": "Connection and introduction requests",
    "messages": "Messages",
    "verification": "Verification updates",
    "events": "Events and programmes",
    "work": "Work applications",
    "team": "Your organisations",
    "support": "Answers from our support team",
    "account": "Security and account notices",
}
ALWAYS = {"account"}
NO_EMAIL = {"for_you"}  # nobody asked for these, so they come by email only when a person ticks it


async def notify(db: Db, user_id: UUID, category: str, title: str, body: str = "", link: str | None = None, dedupe: str | None = None, email: bool = True) -> None:
    async with db.system():
        pref = await db.one("select in_app, email, whatsapp, push from notification_preferences where user_id = %(u)s and category = %(c)s", u=user_id, c=category)
        in_app = pref["in_app"] if pref and category not in ALWAYS else True
        by_email = email and (pref["email"] if pref and category not in ALWAYS else category not in NO_EMAIL)
        new = None
        if dedupe or in_app:
            new = await db.val(
                """insert into notifications (user_id, category, title, body, link, dedupe_key, read_at)
                   values (%(u)s, %(c)s, %(t)s, %(b)s, %(l)s, %(d)s, case when %(show)s then null else now() end)
                   on conflict (user_id, dedupe_key) do nothing returning id""",
                u=user_id, c=category, t=title, b=body, l=link, d=dedupe, show=in_app,
            )
            if not new:
                return
        if not pref or pref["push"] or category in ALWAYS:  # only to phones where the person switched it on
            await push.queue(db, user_id, category, title, link, new if in_app else None)
        if pref and pref["whatsapp"] and category not in ALWAYS:  # only when the person ticked it and linked a number
            await db.run("""insert into whatsapp_outbox (user_id, category, title, path) select user_id, %(c)s, %(t)s, %(l)s from whatsapp_links w where user_id = %(u)s and linked_at is not null and paused_at is null
                and exists (select 1 from feature_flags where key = 'whatsapp' and enabled)""", u=user_id, c=category, t=title, l=link or "/account/notifications")
        if by_email:
            await db.run(
                """insert into email_outbox (user_id, to_email, category, subject, body_text, link)
                   select id, email, %(c)s, %(t)s, %(b)s, %(l)s from users where id = %(u)s and email is not null and status in ('active','suspended')""",
                u=user_id, c=category, t=title, b=body or title, l=mail.admin(link) if link and link.startswith("/admin") else mail.web(link),
            )


async def notify_org(db: Db, org: UUID, perm: str, category: str, title: str, body: str = "", link: str | None = None, dedupe: str | None = None, skip: UUID | None = None, email: bool = True) -> None:
    async with db.system():
        people: list[dict[str, Any]] = await db.all(
            """select distinct m.user_id from organisation_members m join member_roles r on r.membership_id = m.id
               join role_permissions p on p.role_code = r.role_code and p.permission_code = %(p)s
               where m.organisation_id = %(o)s and m.status = 'active'""", o=org, p=perm)
    for p in people:
        if p["user_id"] != skip:
            await notify(db, p["user_id"], category, title, body, link, dedupe, email)


async def queue_email(db: Db, to: str, category: str, subject: str, body: str, link: str | None) -> None:
    async with db.system():
        await db.run("insert into email_outbox (to_email, category, subject, body_text, link) values (%(e)s, %(c)s, %(s)s, %(b)s, %(l)s)",
                     e=to, c=category, s=subject, b=body, l=link)


async def tell_owner(db: Db, title: str, body: str = "", link: str = "/admin/access", *, skip: UUID | None = None) -> None:
    """The owner hears about every change in who can reach the admin panel."""
    async with db.system():
        owner = await db.val("select user_id from staff_roles where role_code = 'super_admin' and ended_at is null")
    if owner and owner != skip:
        await notify(db, owner, "account", title, body, link)


async def security_mail(db: Db, user_id: UUID, title: str, text: str, link: str = "/account/security") -> None:
    async with db.system():
        u = await db.one("select display_name, email from users where id = %(u)s and email is not null", u=user_id)
    if u:
        await notify(db, user_id, "account", title, text, link, email=False)
        await mail.send_template(db, "security_alert", u["email"], {"name": u["display_name"], "title": title, "text": text}, link=link, user_id=user_id, stream="security")

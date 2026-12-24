"""Moves approved wording and pages live. Used by the admin panel at once, and by the worker at a set time."""
from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from .batch import Faults, each
from .context import write_audit
from .db import Db, transaction


async def put_live(db: Db, change: dict[str, Any]) -> None:
    async with db.system():
        await db.run("update site_changes set status = 'replaced' where key = %(k)s and status = 'published'", k=change["key"])
        await db.run("update site_changes set status = 'published', published_at = now() where id = %(i)s", i=change["id"])
        await db.run("update site_fields set value = (select value from site_changes where id = %(i)s) where key = %(k)s", i=change["id"], k=change["key"])


async def publish_article(db: Db, a: dict[str, Any]) -> None:
    """Replaces the live version. The old version is kept, and stays readable for legal documents."""
    async with db.system():
        await db.run("update articles set status = 'archived' where kind = %(k)s and slug = %(s)s and status = 'published'", k=a["kind"], s=a["slug"])
        await db.run("update articles set status = 'published', published_at = now(), effective_on = case when kind = 'legal' then coalesce(effective_on, current_date) else effective_on end where id = %(i)s", i=a["id"])
        if a["kind"] == "legal" and a["slug"] in ("terms", "privacy"):
            await db.run("update system_settings set value = jsonb_set(value, array[%(s)s], to_jsonb(%(v)s::text)) where key = 'legal_versions'", s=a["slug"], v=a["version"])
            if a["material_change"]:
                await db.run("update system_settings set value = jsonb_set(value, array[%(s)s], jsonb_build_object('version', %(v)s::text, 'since', now())) where key = 'legal_required'", s=a["slug"], v=a["version"])


async def tell_everyone(db: Db, title: str, body: str, link: str, dedupe: str, web_url: str) -> int:
    """A legal change goes to every active account, whatever their email choices."""
    async with db.system():
        await db.run("""insert into notifications (user_id, category, title, body, link, dedupe_key) select id, 'account', %(t)s, %(b)s, %(l)s, %(d)s from users where status = 'active' on conflict do nothing""", t=title, b=body, l=link, d=dedupe)
        return await db.run("""insert into email_outbox (user_id, to_email, category, subject, body_text, link) select id, email, 'account', %(t)s, %(b)s, %(l)s from users where status = 'active' and email is not null""", t=title, b=body, l=web_url + link)


async def announce_legal(db: Db, a: dict[str, Any], on: date) -> None:
    from .config import settings
    today = on <= datetime.now(UTC).date()
    when = "today" if today else f"on {on.day} {on:%B %Y}"
    await tell_everyone(db, f"{a['title']} changes {when}", f"What is changing: {a['change_summary']}\nYou will be asked to accept the new version when it takes effect. If you do not agree, you can export your data and delete your account.",
                        f"/legal/{a['slug']}?version={a['version']}", f"legal:{a['slug']}:{a['version']}", settings().web_url)


async def scheduled() -> int:
    """Worker job: anything approved whose time has come."""
    async def change(db: Db, x: dict[str, Any]) -> None:
        if c := await db.one("select * from site_changes where id = %(i)s and status = 'scheduled' and publish_at <= now() for update skip locked", i=x["id"]):
            await put_live(db, c)
            await write_audit(db, None, None, "site.published", target=("site_field", c["key"]), changes={"change": c["id"]})

    async def article(db: Db, x: dict[str, Any]) -> None:
        if a := await db.one("select * from articles where id = %(i)s and status = 'scheduled' and publish_at <= now() for update skip locked", i=x["id"]):
            await publish_article(db, a)
            await write_audit(db, None, None, "content.published", target=("article", a["id"]), changes={"slug": a["slug"], "version": a["version"]})
    async with transaction() as db:
        changes = await db.all("select id from site_changes where status = 'scheduled' and publish_at <= now() order by publish_at")
        articles = await db.all("select id from articles where status = 'scheduled' and publish_at <= now() order by publish_at")
        await db.run("update site_notices set status = 'ended' where status = 'live' and ends_at < now()")
    faults = Faults()
    n = await each(faults, "text", changes, change) + await each(faults, "article", articles, article)
    faults.report()
    return n


async def legal_to_accept(db: Db, uid: Any) -> list[dict[str, Any]]:
    """Documents with a material change since this person last agreed."""
    async with db.system():
        need = await db.val("select value from system_settings where key = 'legal_required'") or {}
        out = []
        for slug, r in need.items():
            row = await db.one("""select a.slug, a.title, a.version, a.effective_on, a.change_summary from articles a where a.kind = 'legal' and a.slug = %(s)s and a.status = 'published'
                and not exists (select 1 from user_consents c where c.user_id = %(u)s and c.document = %(s)s and c.granted and c.created_at >= %(t)s::timestamptz)""", s=slug, u=uid, t=r["since"])
            if row:
                out.append(row)
        return out

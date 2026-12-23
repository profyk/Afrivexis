"""Scam protection: advice, the staff queue and cautions on a company."""
from typing import Any
from uuid import UUID

from fastapi import APIRouter

from ..context import Public, User
from ..errors import not_found
from ..notify import notify, notify_org
from ..scam import SAFE_STEPS, SIGNS
from .common import In, Reason, Short

router = APIRouter(tags=["safety"])


@router.get("/safety/advice")
async def advice(ctx: Public):
    return {"signs": [{"code": c, "advice": a} for c, _, a in SIGNS], "steps": SAFE_STEPS}


async def report_made(ctx: Any, report: UUID, kind: str, target: UUID, reason: str) -> None:
    """Links a report to the organisation behind it, and calls staff at once for a scam."""
    async with ctx.db.system() as db:
        org = await db.val({
            "company": "select id from organisations where id = %(i)s", "rfq": "select organisation_id from rfqs where id = %(i)s", "event": "select organisation_id from events where id = %(i)s",
            "message": "select sender_org from messages where id = %(i)s", "opportunity": "select submitted_by_org from opportunities where id = %(i)s", "story": "select organisation_id from stories where id = %(i)s", "media": "select organisation_id from media where id = %(i)s", "showcase": "select organisation_id from showcases where id = %(i)s", "client_invoice": "select organisation_id from sales_invoices where id = %(i)s"}.get(kind, "select null::uuid where %(i)s::uuid is null"), i=target)
        need = (await db.val("select value from system_settings where key = 'safety_rules'") or {}).get("urgent_reports", 3)
        people = await db.val("select count(distinct reporter_id) from user_reports where reason in ('scam','abuse') and created_at > now() - interval '30 days' and ((%(o)s::uuid is not null and organisation_id = %(o)s) or target_id = %(t)s) and id <> %(r)s", o=org, t=target, r=report) + 1
        urgent = reason == "scam" or people >= need
        await db.run("update user_reports set organisation_id = %(o)s, priority = %(p)s where id = %(r)s", o=org, p="urgent" if urgent else "normal", r=report)
        staff = await db.all("select distinct s.user_id from staff_roles s join role_permissions p on p.role_code = s.role_code and p.permission_code = 'reports.handle' where s.ended_at is null") if urgent else []
    for s in staff:
        await notify(ctx.db, s["user_id"], "team", "A scam report needs checking" if reason == "scam" else f"{people} people reported the same thing", f"About: {kind.replace('_', ' ')}", "/admin/safety", f"safety:{org or target}:{people}")


@router.get("/desk/safety")
async def queue(ctx: User):
    await ctx.require_staff("reports.handle")
    async with ctx.db.system() as db:
        orgs = await db.all("""select o.id, o.name, o.status, o.verification_level, o.created_at, o.caution_note, o.caution_at, c.slug,
              (select count(*) from user_reports r where r.organisation_id = o.id and r.status in ('open','investigating')) as open_reports,
              (select count(distinct r.reporter_id) from user_reports r where r.organisation_id = o.id and r.created_at > now() - interval '30 days') as reporters,
              (select coalesce(json_object_agg(x.code, x.n), '{}') from (select code, count(*) as n from safety_signals s where s.organisation_id = o.id and s.created_at > now() - interval '30 days' group by code) x) as signals
            from organisations o join company_profiles c on c.organisation_id = o.id where o.status <> 'closed' and (o.caution_note is not null
              or exists (select 1 from user_reports r where r.organisation_id = o.id and r.status in ('open','investigating')) or exists (select 1 from safety_signals s where s.organisation_id = o.id and s.created_at > now() - interval '30 days'))
            order by 9 desc, 10 desc limit 100""")
        urgent = await db.all("select id, target_type, target_id, reason, details, status, organisation_id, created_at from user_reports where status in ('open','investigating') and priority = 'urgent' order by created_at limit 100")
        return {"organisations": orgs, "urgent_reports": urgent, "rules": await db.val("select value from system_settings where key = 'safety_rules'")}


class CautionIn(In):
    note: Short | None  # shown to everyone who opens the page; empty removes it
    reason: Reason


@router.put("/desk/safety/organisations/{org}/caution")
async def set_caution(org: UUID, body: CautionIn, ctx: User):
    """A visible caution while staff look into it. Suspension stays a separate, stronger step."""
    await ctx.require_staff("reports.handle")
    async with ctx.db.system() as db:
        if not await db.run("update organisations set caution_note = %(n)s, caution_at = case when %(n)s::text is null then null else now() end, caution_by = %(u)s where id = %(o)s and status <> 'closed'", n=body.note, u=ctx.uid, o=org):
            raise not_found("This organisation")
    await ctx.audit("safety.caution_set" if body.note else "safety.caution_removed", org=org, target=("organisation", org), reason=body.reason)
    await notify_org(ctx.db, org, "org.read", "account", "A caution is showing on your page" if body.note else "The caution on your page was removed", f"It says: {body.note}\nReply to support if you think this is wrong." if body.note else "", f"/orgs/{org}")
    return {"ok": True}

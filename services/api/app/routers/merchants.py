"""Everything one merchant account has posted, in one list. A merchant account is an organisation of any kind, also one person."""
from typing import Any
from uuid import UUID

from fastapi import APIRouter

from ..context import User

router = APIRouter(tags=["merchants"])

# What a person sees here follows the permission that lets them post it. Each row says where to go next, and how many people answered.
POSTS: list[tuple[str, str]] = [
    ("opps.submit", """select 'opportunity' as kind, o.id, o.title, app.effective_status(o.status, o.closes_at) as status, o.created_at, o.closes_at, o.category as detail,
        case when o.accepts_applications then (select count(*) from applications a where a.opportunity_id = o.id and a.status <> 'withdrawn') end as answers,
        (select count(*) from applications a where a.opportunity_id = o.id and a.status = 'submitted') as waiting,
        case when o.official then '/orgs/' || %(t)s::text || '/official' when o.accepts_applications then '/orgs/' || %(t)s::text || '/listings/' || o.id else '/opportunities/' || o.id end as link
        from opportunities o where o.submitted_by_org = %(o)s"""),
    ("rfq.manage", """select 'rfq', r.id, r.title, case when r.status = 'open' and r.closes_at <= now() then 'closed' else r.status end, r.created_at, r.closes_at, null,
        (select count(*) from quotations q where q.rfq_id = r.id and q.status not in ('draft','withdrawn')),
        (select count(*) from clarifications c where c.rfq_id = r.id and c.answer is null), '/rfqs/' || r.id
        from rfqs r where r.organisation_id = %(o)s"""),
    ("events.manage", """select 'event', e.id, e.title, case when e.status = 'published' and e.ends_at < now() then 'finished' else e.status end, e.created_at, e.starts_at, e.kind,
        (select count(*) from event_registrations g where g.event_id = e.id and g.status in ('registered','attended')), 0, '/orgs/' || %(t)s::text || '/events/' || e.id
        from events e where e.organisation_id = %(o)s"""),
    ("company.edit", """select 'offering', f.id, f.name, case when f.review_status = 'waiting' and f.is_public then 'in_review' when f.review_status = 'refused' then 'refused' when f.is_public and p.published and (f.review_status = 'not_needed' or app.may_sell_here(f.organisation_id)) then 'published' else 'hidden' end, f.created_at, null::timestamptz, f.kind, null, 0, '/orgs/' || %(t)s::text || '/company'
        from company_offerings f join company_profiles p on p.organisation_id = f.organisation_id where f.organisation_id = %(o)s"""),
    ("company.edit", """select 'transport', t.id, t.title, case when not t.is_public then 'hidden' when p.published and app.may_carry(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods) then 'published' else 'needs_papers' end, t.created_at, null, t.mode, null, 0, '/orgs/' || %(t)s::text || '/transport'
        from transport_services t join company_profiles p on p.organisation_id = t.organisation_id where t.organisation_id = %(o)s"""),
    ("company.edit", """select 'extractives', a.id, a.title, case when not a.is_public then 'hidden' when a.review_status = 'refused' then 'refused' when not app.may_extract(a.organisation_id, a.activity) then 'needs_papers' when a.review_status = 'waiting' then 'in_review' when p.published then 'published' else 'hidden' end, a.created_at, null, a.activity, null, 0, '/orgs/' || %(t)s::text || '/extractives'
        from extractives_adverts a join company_profiles p on p.organisation_id = a.organisation_id where a.organisation_id = %(o)s"""),
    ("company.edit", """select 'produce', f.id, f.name, case when not f.is_public then 'hidden' when f.sold_out then 'sold_out' when f.available_until < current_date then 'finished' when not p.published then 'hidden' when not app.may_farm(f.organisation_id, f.kind) then 'needs_papers'
        when f.kind = 'livestock' and f.healthy_at < now() - interval '30 days' then 'needs_health' else 'published' end, f.created_at, f.available_until::timestamptz, f.kind, null, 0, '/orgs/' || %(t)s::text || '/farming'
        from farm_produce f join company_profiles p on p.organisation_id = f.organisation_id where f.organisation_id = %(o)s"""),
    ("company.edit", """select 'story', s.id, s.title, s.status, s.created_at, null, s.kind, null, 0, '/orgs/' || %(t)s::text || '/stories/' || s.id
        from stories s where s.organisation_id = %(o)s"""),
    ("company.edit", """select 'showcase', w.id, w.title, w.status, w.created_at, null, w.stage, null, 0, '/orgs/' || %(t)s::text || '/showcases/' || w.id
        from showcases w where w.organisation_id = %(o)s"""),
    ("programme.manage", """select 'campaign', c.id, c.title, c.status, c.created_at, c.ends_on::timestamptz, c.topic, null, 0, '/orgs/' || %(t)s::text || '/campaigns/' || c.id
        from campaigns c where c.organisation_id = %(o)s"""),
    ("programme.manage", """select 'programme', g.id, g.name, g.status, g.created_at, g.ends_on::timestamptz, null, null, 0, '/orgs/' || %(t)s::text || '/programmes'
        from programmes g where g.organisation_id = %(o)s"""),
    ("investment.manage", """select 'investor_page', i.id, i.name, case when i.published and i.check_expires_on >= current_date then 'published' else 'hidden' end, i.created_at, null, i.kind,
        (select count(*) from investment_interests x where x.investor_id = i.id), (select count(*) from investment_interests x where x.investor_id = i.id and x.status = 'pending' and x.started_by = 'business'), '/portal/investors'
        from investor_profiles i where i.organisation_id = %(o)s"""),
    ("investment.manage", """select 'case', k.id, k.title, case when k.published and k.check_expires_on >= current_date then 'published' else 'hidden' end, k.created_at, null, k.stage,
        (select count(*) from investment_interests x where x.case_id = k.id), (select count(*) from investment_interests x where x.case_id = k.id and x.status = 'pending' and x.started_by = 'investor'), '/orgs/' || %(t)s::text || '/investment'
        from investment_cases k where k.organisation_id = %(o)s"""),
]


@router.get("/organisations/{org}/posts")
async def posts(org: UUID, ctx: User) -> dict[str, Any]:
    await ctx.require(org, "org.read")
    parts = [sql for permission, sql in POSTS if await ctx.can(org, permission)]
    if not parts:
        return {"items": [], "total": 0, "waiting": 0, "live": 0}
    async with ctx.db.system() as db:  # permission is checked above, and every part names this one organisation
        rows = await db.all(f"select * from ({' union all '.join(parts)}) x(kind, id, title, status, created_at, closes_at, detail, answers, waiting, link) order by created_at desc limit 300", o=org, t=str(org))  # noqa: S608
    return {"items": rows, "total": len(rows), "waiting": sum(r["waiting"] for r in rows), "live": sum(r["status"] in ("verified_active", "unverified_lead", "open", "published", "live", "active") for r in rows)}

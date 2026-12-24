"""Reminders that go out by themselves, once an hour. Each kind is one question to the database and one message.
A dedupe key in each message makes sure that nobody gets the same reminder twice."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from .batch import Faults, each
from .db import Db, transaction
from .notify import notify, notify_org
from .papers import EVERY

Row = dict[str, Any]
KINDS: list[tuple[str, str, Callable[[Db, Row], Awaitable[None]]]] = []


def reminder(sql: str) -> Callable[[Callable[[Db, Row], Awaitable[None]]], Callable[[Db, Row], Awaitable[None]]]:
    def keep(send: Callable[[Db, Row], Awaitable[None]]) -> Callable[[Db, Row], Awaitable[None]]:
        KINDS.append((send.__name__, sql, send))
        return send
    return keep


# Everyone's saved closing dates can be a very long list, so the database leaves out who was told already.
@reminder("""select * from (select sv.id, sv.user_id, o.id as opportunity, o.title, case when o.closes_at < now() + interval '2 days' then 2 else 7 end as days, (o.closes_at at time zone 'UTC')::date as last from saved_opportunities sv join opportunities o on o.id = sv.opportunity_id
      where sv.remind and sv.stage in ('saved','preparing') and o.status in ('verified_active','unverified_lead','upcoming') and o.closes_at between now() and now() + interval '7 days') x
    where not exists (select 1 from notifications n where n.user_id = x.user_id and n.dedupe_key = 'due:' || x.opportunity || ':' || x.days || ':' || x.last)""")
async def closing_date(db: Db, r: Row) -> None:
    await notify(db, r["user_id"], "deadlines", f"Closes within {r['days']} days: {r['title'][:120]}", "Check the date on the original notice before you submit.", f"/opportunities/{r['opportunity']}", f"due:{r['opportunity']}:{r['days']}:{r['last']}")


@reminder("""select c.*, case when valid_until <= current_date then 0 when valid_until <= current_date + 14 then 14 else 45 end as step from compliance_items c join organisations o on o.id = c.organisation_id and o.status = 'active'
    where valid_until between current_date - 1 and current_date + 45""")
async def company_document(db: Db, c: Row) -> None:
    text = "has expired" if c["step"] == 0 else f"expires on {c['valid_until']:%d %B %Y}"
    await notify_org(db, c["organisation_id"], "docs.manage", "deadlines", f"{c['name']} {text}", "Renew it before your next bid.", f"/orgs/{c['organisation_id']}/compliance", f"comp:{c['id']}:{c['valid_until']}:{c['step']}")


@reminder("select e.id, e.title, r.user_id, e.starts_at from events e join event_registrations r on r.event_id = e.id and r.status = 'registered' where e.status = 'published' and e.starts_at between now() and now() + interval '24 hours'")
async def event(db: Db, e: Row) -> None:
    await notify(db, e["user_id"], "events", f"Tomorrow: {e['title']}", link=f"/events/{e['id']}", dedupe=f"event:{e['id']}:{e['starts_at'].isoformat()}")


@reminder("select id, title, owner_user, coalesce(case when status = 'done' then renews_on end, due_on) as due from compliance_register where owner_user is not null and status <> 'not_applicable' and coalesce(case when status = 'done' then renews_on end, due_on) between current_date and current_date + case when status = 'done' then 30 else 7 end")
async def our_own_compliance(db: Db, c: Row) -> None:
    await notify(db, c["owner_user"], "team", f"Compliance: {c['title']} is due on {c['due']:%d %B %Y}", link="/admin/compliance", dedupe=f"reg:{c['id']}:{c['due']}")


# One message per agreement, its countries and each rule, to everyone who keeps the trade rules.
@reminder("""select distinct s.user_id, d.key, d.name, d.due from (select 'area:' || code as key, name, check_again_on as due from trade_areas where active union all select 'countries:' || m.area_code, 'Countries in ' || a.name, min(m.check_again_on) from trade_area_members m join trade_areas a on a.code = m.area_code and a.active group by m.area_code, a.name
      union all select 'rule:' || id, title, check_again_on from trade_rules where active) d, staff_roles s join role_permissions p on p.role_code = s.role_code and p.permission_code = 'rules.manage' join users u on u.id = s.user_id and u.status = 'active' where s.ended_at is null and d.due <= current_date + 14""")
async def trade_rule(db: Db, r: Row) -> None:
    await notify(db, r["user_id"], "team", f"Check a trade rule again by {r['due']:%d %B %Y}: {r['name'][:120]}", "Open the official page and compare it. After that day we stop showing it.", "/admin/trade", f"trade:{r['key']}:{r['due']}")


# One message per gap, with the first day that one of its facts ends, to everyone who keeps the gaps.
@reminder("""select distinct s.user_id, g.id, g.title, d.due from (select gap_id, min(check_again_on) as due from gap_facts where check_again_on between current_date and current_date + 14 group by gap_id) d join gaps g on g.id = d.gap_id and g.status = 'published',
      staff_roles s join role_permissions p on p.role_code = s.role_code and p.permission_code = 'gaps.edit' join users u on u.id = s.user_id and u.status = 'active' where s.ended_at is null""")
async def gap_figure(db: Db, r: Row) -> None:
    await notify(db, r["user_id"], "team", f"Check a figure again by {r['due']:%d %B %Y}: {r['title'][:120]}", "Open the source and compare it. After that day we stop showing it.", f"/admin/gaps/{r['id']}", f"gap:{r['id']}:{r['due']}")


@reminder("select id, name, organisation_id, user_id, check_expires_on as due from investor_profiles where check_expires_on between current_date and current_date + 45 union all select c.id, c.title, c.organisation_id, null, c.check_expires_on from investment_cases c where c.check_expires_on between current_date and current_date + 45")
async def investment_check(db: Db, v: Row) -> None:
    title, body, key = f"The check on “{v['name']}” ends on {v['due']:%d %B %Y}", "Ask for a new check so your page stays visible.", f"dd:{v['id']}:{v['due']}"
    if v["organisation_id"]:
        await notify_org(db, v["organisation_id"], "investment.manage", "verification", title, body, "/investment", key)
    else:
        await notify(db, v["user_id"], "verification", title, body, "/investment", key)


@reminder("""select o.user_id, d.due from (select count(*) as due from staff_roles where ended_at is null and role_code <> 'super_admin' and coalesce(reviewed_at, created_at) < now() - make_interval(days => (select (value ->> 'review_days')::int from system_settings where key = 'staff_security'))) d,
    staff_roles o where d.due > 0 and o.role_code = 'super_admin' and o.ended_at is null""")
async def staff_roles(db: Db, o: Row) -> None:
    await notify(db, o["user_id"], "team", f"{o['due']} staff {'role needs' if o['due'] == 1 else 'roles need'} a check", "Keep each role that is still needed and end the others.", "/admin/access", f"access:{datetime.now(UTC):%G-%V}")


@reminder("select f.id, f.organisation_id, f.name, f.available_until as last from public_produce f where f.available_until between current_date and current_date + 3")
async def harvest_ends(db: Db, f: Row) -> None:
    await notify_org(db, f["organisation_id"], "company.edit", "deadlines", f"Last days: {f['name'][:120]}", f"Buyers see this until {f['last']:%d %B %Y}. Change the last day if you still have some.", f"/orgs/{f['organisation_id']}/farming", f"harvest:{f['id']}:{f['last']}")


# Animal diseases spread fast, so the owner says again every month that the animals are healthy.
@reminder("select f.id, f.organisation_id, f.name, f.healthy_at from public_produce f where f.kind = 'livestock' and f.healthy_at < now() - interval '25 days'")
async def healthy_animals(db: Db, f: Row) -> None:
    await notify_org(db, f["organisation_id"], "company.edit", "deadlines", f"Are these animals still healthy? {f['name'][:120]}", f"Confirm it before {f['healthy_at'] + timedelta(days=30):%d %B %Y}. After that buyers no longer see the advert.", f"/orgs/{f['organisation_id']}/farming", f"healthy:{f['id']}:{f['healthy_at'].date()}")


@reminder("select t.id, t.title, t.assigned_to, t.due_on, b.organisation_id, b.id as bid from bid_tasks t join bids b on b.id = t.bid_id where t.done_at is null and t.assigned_to is not null and t.due_on between current_date and current_date + 1 and b.stage in ('deciding','preparing')")
async def bid_task(db: Db, t: Row) -> None:
    await notify(db, t["assigned_to"], "deadlines", f"Bid task due: {t['title']}", link=f"/orgs/{t['organisation_id']}/bids/{t['bid']}", dedupe=f"task:{t['id']}:{t['due_on']}")


@reminder("""select b.id, b.organisation_id, b.lead_user, o.title from bids b join opportunities o on o.id = b.opportunity_id where b.stage = 'won' and b.lead_user is not null and b.updated_at between now() - interval '60 days' and now() - interval '14 days'
    and not exists (select 1 from results r where r.organisation_id = b.organisation_id and r.opportunity_id = b.opportunity_id) and exists (select 1 from feature_flags where key = 'results' and enabled)""")
async def result(db: Db, b: Row) -> None:
    await notify(db, b["lead_user"], "team", f"How did it go? {b['title'][:120]}", "Record the contract value and any jobs. You choose whether it counts in our public totals.", f"/orgs/{b['organisation_id']}/results", f"result:{b['id']}", email=False)


async def reminders() -> int:
    n, faults = 0, Faults()
    for name, sql, send in KINDS:
        try:
            async with transaction() as db:
                rows = await db.all(sql)
        except Exception as e:  # noqa: BLE001 - the other kinds still go out
            faults.add(name, e)
            continue
        n += await each(faults, name, rows, send)
    for kind in EVERY:
        try:
            async with transaction() as db:
                n += await kind.ending(db)
        except Exception as e:  # noqa: BLE001
            faults.add(f"{kind.name} papers", e)
    faults.report()
    return n

"""Figures over time, for the charts of the admin panel and the merchant portal. Everything is counted from records. Nothing is estimated."""
from __future__ import annotations

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query

from ..context import User
from ..db import Db
from ..jobs import DEVICE

desk = APIRouter(prefix="/admin/insights", tags=["admin"])
router = APIRouter(tags=["organisations"])
STEPS = {"30": ("day", 30), "90": ("week", 13), "365": ("month", 12)}  # how many points a chart gets
Part = Literal["growth", "app", "merchants", "investors", "listings", "help", "money", "security"]
MERCHANT = "kind <> 'institution'"
WATCHED = ("staff.contact_revealed", "file.opened", "support_access.requested", "support_access.viewed", "user.suspended", "staff.role_granted", "staff.role_ended", "staff.two_step_reset", "staff.locked", "staff.invited")
OPEN = "status in ('verified_active','unverified_lead','upcoming') and coalesce(closes_at, 'infinity'::timestamptz) > now()"


async def over_time(db: Db, table: str, at: str, unit: str, n: int, *, sums: dict[str, str] | None = None, where: str = "true", **p: Any) -> list[dict[str, Any]]:
    """One row for each day, week or month, also for those where nothing happened. The names come from this file, never from a request."""
    sums = sums or {"n": "count(*)"}
    return await db.all(f"""select d::date as day, {", ".join(f"coalesce(x.{k}, 0)::bigint as {k}" for k in sums)}
        from generate_series(date_trunc(%(unit)s, now()) - %(back)s * ('1 ' || %(unit)s)::interval, date_trunc(%(unit)s, now()), ('1 ' || %(unit)s)::interval) d
        left join (select date_trunc(%(unit)s, {at}) as k, {", ".join(f"{v} as {k}" for k, v in sums.items())} from {table}
            where {at} >= date_trunc(%(unit)s, now()) - %(back)s * ('1 ' || %(unit)s)::interval and {where} group by 1) x on x.k = d order by d""", unit=unit, back=n - 1, **p)  # noqa: S608


@desk.get("")
async def insights(ctx: User, days: Literal["30", "90", "365"] = "30", part: Annotated[list[Part] | None, Query()] = None):
    """Members, app use, merchants, investors, listings, the help desk, money and security: the parts asked for, or all of them. Each part is left out for a role that may not see it, and office staff see their own countries."""
    await ctx.require_staff("dashboard.read")
    unit, n = STEPS[days]
    out: dict[str, Any] = {"unit": unit}

    async def scope(*perms: str) -> tuple[bool, list[str] | None]:
        for p in perms:
            if await ctx.staff_can(p):
                return True, await ctx.staff_countries(p)
        return False, None

    people, organisations, tickets, listings = await scope("insights.read", "users.find"), await scope("insights.read", "orgs.find"), await scope("insights.read", "tickets.manage"), await scope("dashboard.read")
    merchants, investors = organisations, await scope("insights.read", "diligence.do")
    money, security = await ctx.staff_can("finance.read"), await ctx.staff_can("security.read")
    may = {"growth": people[0] or organisations[0], "app": people[0], "merchants": merchants[0], "investors": investors[0], "listings": True, "help": tickets[0], "money": money, "security": security}
    out["parts"] = [k for k, yes in may.items() if yes]
    want = set(part or out["parts"])
    async with ctx.db.system() as db:
        async def moved(table: str, at: str, place: str, c: list[str] | None, where: str = "true") -> dict[str, Any]:
            mine = f"{where} and (%(c)s::text[] is null or {place} = any(%(c)s))"
            points = await over_time(db, table, at, unit, n, where=mine, c=c)
            before = await db.val(f"select count(*) from {table} where {at} >= date_trunc(%(u)s, now()) - %(a)s * ('1 ' || %(u)s)::interval and {at} < date_trunc(%(u)s, now()) - %(b)s * ('1 ' || %(u)s)::interval and {mine}", u=unit, a=2 * n - 1, b=n - 1, c=c)  # noqa: S608
            start = await db.val(f"select count(*) from {table} where {at} < date_trunc(%(u)s, now()) - %(b)s * ('1 ' || %(u)s)::interval and {mine}", u=unit, b=n - 1, c=c)  # noqa: S608
            return {"points": points, "total": sum(x["n"] for x in points), "before": before, "start": start}

        if people[0] and "growth" in want:
            c = people[1]
            out["people"] = await moved("users u", "u.created_at", "app.user_country(u.id)", c, "u.account_kind = 'customer'")
            out["people_by_country"] = await db.all("""select p.country_code as code, count(*) as n from user_profiles p join users u on u.id = p.user_id and u.status = 'active' and u.account_kind = 'customer'
                where p.country_code is not null and (%(c)s::text[] is null or p.country_code = any(%(c)s)) group by 1 order by 2 desc, 1 limit 8""", c=c)
            out["steps"] = await db.one("""select count(*) as joined, count(*) filter (where u.onboarded_at is not null) as profile,
                count(*) filter (where exists (select 1 from organisation_members m where m.user_id = u.id and m.status = 'active')) as business,
                count(*) filter (where exists (select 1 from organisation_members m join organisations o on o.id = m.organisation_id and o.verification_level >= 2 where m.user_id = u.id and m.status = 'active')) as checked
                from users u where u.status = 'active' and u.account_kind = 'customer' and (%(c)s::text[] is null or app.user_country(u.id) = any(%(c)s))""", c=c)
        if people[0] and "app" in want:
            c = people[1]
            out["usage"] = await db.one("""select count(*) as members, count(*) filter (where last_seen_at >= current_date) as today, count(*) filter (where last_seen_at > now() - interval '7 days') as week, count(*) filter (where last_seen_at > now() - interval '30 days') as month,
                count(*) filter (where last_seen_at > now() - interval '60 days' and last_seen_at <= now() - interval '30 days') as quiet from users u where u.status = 'active' and u.account_kind = 'customer' and (%(c)s::text[] is null or app.user_country(u.id) = any(%(c)s))""", c=c) or {}
            # Kept each day since the count began. For a week or a month we show its busiest day.
            daily = "(select day, key, sum(n) as n from daily_numbers where %(c)s::text[] is null or country_code = any(%(c)s) group by 1, 2) x"
            keys = ("active", "merchants", "app", "web", "android", "ios")
            out["usage"]["points"] = await over_time(db, daily, "x.day::timestamp", unit, n, sums={k: f"max(x.n) filter (where x.key = '{k}')" for k in keys}, c=c)
            out["usage"]["since"] = await db.val("select min(day) from daily_numbers")
            out["devices"] = await db.all(f"""select {DEVICE} as kind, count(distinct u.id) as n from auth.sessions s join users u on u.id = s.user_id and u.account_kind = 'customer'
                where coalesce(s.refreshed_at at time zone 'utc', s.updated_at, s.created_at) > now() - interval '30 days' and (%(c)s::text[] is null or app.user_country(u.id) = any(%(c)s)) group by 1 order by 2 desc""", c=c)  # noqa: S608
            out["phones"] = await db.one("""select count(distinct d.user_id) as people, count(*) filter (where d.platform = 'android') as android, count(*) filter (where d.platform = 'ios') as ios from push_devices d join users u on u.id = d.user_id and u.account_kind = 'customer'
                where %(c)s::text[] is null or app.user_country(u.id) = any(%(c)s)""", c=c)
        if merchants[0] and "merchants" in want:
            c = merchants[1]
            out["merchants"] = await moved("organisations", "created_at", "country_code", c, MERCHANT)
            here = "o.status = 'active' and o.kind <> 'institution' and (%(c)s::text[] is null or o.country_code = any(%(c)s))"
            out["merchants_by_kind"] = await db.all(f"select case when o.international then 'international' else o.kind end as kind, count(*) as n from organisations o where {here} group by 1 order by 2 desc", c=c)  # noqa: S608
            out["merchant_steps"] = await db.one(f"""select count(*) as opened, count(*) filter (where exists (select 1 from company_profiles p where p.organisation_id = o.id and p.published)) as published, count(*) filter (where o.verification_level >= 2) as checked,
                count(*) filter (where exists (select 1 from rfqs r where r.organisation_id = o.id and r.status <> 'draft') or exists (select 1 from quotations q where q.organisation_id = o.id and q.submitted_at is not null)) as trading,
                count(*) filter (where exists (select 1 from subscriptions s where s.organisation_id = o.id and s.status = 'active' and s.origin = 'payment')) as paying from organisations o where {here}""", c=c)  # noqa: S608
            out["merchants_by_sector"] = await db.all(f"select s.name, count(*) as n from company_sectors x join sectors s on s.id = x.sector_id join organisations o on o.id = x.organisation_id where {here} group by 1 order by 2 desc, 1 limit 8", c=c)  # noqa: S608
        if investors[0] and "investors" in want:
            c = investors[1]
            table, at = "investor_profiles i left join organisations o on o.id = i.organisation_id", "coalesce(o.country_code, app.user_country(i.user_id))"
            out["investors"] = await moved(table, "i.created_at", at, c)
            mine = f"(%(c)s::text[] is null or {at} = any(%(c)s))"
            out["investor_steps"] = await db.one(f"select count(*) as pages, count(*) filter (where i.published) as published, count(*) filter (where i.checked_on is not null and coalesce(i.check_expires_on, 'infinity') >= current_date) as checked from {table} where {mine}", c=c)  # noqa: S608
            out["investors_by_kind"] = await db.all(f"select i.kind, count(*) as n from {table} where {mine} group by 1 order by 2 desc", c=c)  # noqa: S608
            cases = "investment_cases k join organisations o on o.id = k.organisation_id"
            theirs = "(%(c)s::text[] is null or o.country_code = any(%(c)s))"
            out["raising"] = await db.one(f"select count(*) as cases, count(*) filter (where k.published) as published from {cases} where {theirs}", c=c)  # noqa: S608
            talks = f"investment_interests t join {cases.replace(' k join', ' k on k.id = t.case_id join')}"
            asked = await over_time(db, talks, "t.created_at", unit, n, where=theirs, c=c)
            agreed = await over_time(db, talks, "t.decided_at", unit, n, where=f"t.status = 'accepted' and {theirs}", c=c)
            out["introductions"] = [{"day": a["day"], "asked": a["n"], "accepted": b["n"]} for a, b in zip(asked, agreed, strict=True)]
        if organisations[0] and "growth" in want:
            c = organisations[1]
            out["organisations"] = await moved("organisations", "created_at", "country_code", c)
            out["organisations_by_country"] = await db.all("select country_code as code, count(*) as n from organisations where status = 'active' and (%(c)s::text[] is null or country_code = any(%(c)s)) group by 1 order by 2 desc, 1 limit 8", c=c)
            out["organisations_by_level"] = await db.all("select l as level, (select count(*) from organisations where status = 'active' and verification_level = l and (%(c)s::text[] is null or country_code = any(%(c)s))) as n from generate_series(0, 4) l", c=c)
        c = listings[1]
        if "listings" in want:
            out["opportunities"] = await moved("opportunities", "first_published_at", "country_code", c)
            out["opportunities_by_category"] = await db.all(f"select category, count(*) as n from opportunities where {OPEN} and (%(c)s::text[] is null or country_code = any(%(c)s)) group by 1 order by 2 desc", c=c)  # noqa: S608
            out["opportunities_by_country"] = await db.all(f"select country_code as code, count(*) as n from opportunities where {OPEN} and (%(c)s::text[] is null or country_code = any(%(c)s)) group by 1 order by 2 desc, 1 limit 8", c=c)  # noqa: S608
        if tickets[0] and "help" in want:
            c = tickets[1]
            asked = await moved("support_tickets", "created_at", "country_code", c)
            solved = await over_time(db, "support_tickets", "solved_at", unit, n, where="(%(c)s::text[] is null or country_code = any(%(c)s))", c=c)
            out["tickets"] = {**asked, "points": [{"day": a["day"], "asked": a["n"], "solved": b["n"]} for a, b in zip(asked["points"], solved, strict=True)]}
            out["tickets_by_category"] = await db.all("select category, count(*) as n from support_tickets where status in ('open','waiting') and (%(c)s::text[] is null or country_code = any(%(c)s)) group by 1 order by 2 desc", c=c)
        if money and "money" in want:  # before Paystack's fee and before refunds. Test payments are never counted
            coins = [r["currency"] for r in await db.all("select distinct currency from payments where status = 'paid' and not test order by 1")]
            out["money"] = [{"currency": m, "points": await over_time(db, "payments", "paid_at", unit, n, sums={"n": "sum(received_minor)"}, where="status = 'paid' and not test and currency = %(m)s", m=m)} for m in coins]
            for m in out["money"]:
                m["total"] = sum(x["n"] for x in m["points"])
                m |= await db.one("""select coalesce(sum(received_minor) filter (where paid_at < date_trunc(%(u)s, now()) - %(b)s * ('1 ' || %(u)s)::interval), 0)::bigint as before,
                    coalesce(sum(received_minor) filter (where purpose = 'plan' and paid_at >= date_trunc(%(u)s, now()) - %(b)s * ('1 ' || %(u)s)::interval), 0)::bigint as plans, coalesce(sum(fee_minor) filter (where paid_at >= date_trunc(%(u)s, now()) - %(b)s * ('1 ' || %(u)s)::interval), 0)::bigint as fees
                    from payments where status = 'paid' and not test and currency = %(m)s and paid_at >= date_trunc(%(u)s, now()) - %(a)s * ('1 ' || %(u)s)::interval""", u=unit, a=2 * n - 1, b=n - 1, m=m["currency"]) or {}
            out["payments"] = await over_time(db, "payments", "created_at", unit, n, sums={"paid": "count(*) filter (where status = 'paid')", "failed": "count(*) filter (where status = 'failed')"}, where="not test")
            out["plans"] = await db.all("select p.code, p.name, count(s.id) as n from subscription_plans p left join subscriptions s on s.plan_code = p.code and s.status = 'active' and (s.ends_at is null or s.ends_at > now()) group by p.code order by 3 desc, p.sort")
        if security and "security" in want:
            out["refused"] = await over_time(db, "audit_logs", "created_at", unit, n, sums={"staff": "count(*) filter (where actor_kind = 'staff')", "members": "count(*) filter (where actor_kind <> 'staff')"}, where="result <> 'ok'")
            out["refused_actions"] = await db.all("""select coalesce(a.changes->'needed'->>0, a.action) as action, min(p.description) as needed, count(*) as n from audit_logs a left join permissions p on p.code = a.changes->'needed'->>0
                where a.result <> 'ok' and a.created_at > now() - %(d)s * interval '1 day' group by 1 order by 3 desc, 1 limit 8""", d=int(days))
            out["watched"] = await db.all("select action, count(*) as n from audit_logs where action = any(%(a)s) and result = 'ok' and created_at > now() - %(d)s * interval '1 day' group by 1 order by 2 desc, 1", a=list(WATCHED), d=int(days))
            out["safety"] = await db.one("""select count(*) filter (where u.account_kind = 'staff') as staff, count(*) filter (where u.account_kind = 'staff' and not x.steps) as staff_open, count(*) filter (where u.account_kind = 'customer') as members, count(*) filter (where u.account_kind = 'customer' and x.steps) as members_two_step,
                (select count(*) from staff_profiles where locked_at is not null) as locked, (select count(*) from users where status = 'suspended') as suspended
                from users u cross join lateral (select exists (select 1 from auth.mfa_factors f where f.user_id = u.id and f.status = 'verified') as steps) x where u.status = 'active'""")
    return out


@router.get("/organisations/{org}/pulse")
async def pulse(org: UUID, ctx: User):
    """What moves in one business, month by month. Each part needs the permission that opens its own page."""
    await ctx.require(org, "org.read")
    out: dict[str, Any] = {}
    db, month = ctx.db, ("month", 12)
    if await ctx.can(org, "quote.read") and await ctx.on("rfqs"):
        out["quotes"] = {"points": await over_time(db, "quotations", "submitted_at", *month, sums={"sent": "count(*)", "won": "count(*) filter (where status = 'awarded')"}, where="organisation_id = %(o)s", o=org),
                         **(await db.one("select count(*) filter (where status in ('submitted','shortlisted')) as waiting, count(*) filter (where status = 'awarded') as won, count(*) filter (where status = 'unsuccessful') as lost from quotations where organisation_id = %(o)s", o=org) or {})}
    if await ctx.can(org, "rfq.manage") and await ctx.on("rfqs"):
        out["requests"] = await db.one("""select count(*) filter (where r.status = 'open') as open, coalesce(sum((select count(*) from quotations q where q.rfq_id = r.id and q.status in ('submitted','shortlisted'))) filter (where r.status in ('open','closed')), 0)::int as answers
            from rfqs r where r.organisation_id = %(o)s""", o=org)
    if await ctx.can(org, "sales.read") and await ctx.on("client_invoices"):
        coins = [r["currency"] for r in await db.all("select currency, max(issued_on) from sales_invoices where organisation_id = %(o)s and kind = 'invoice' and status <> 'draft' group by 1 order by 2 desc limit 3", o=org)]
        out["sales"] = []
        for m in coins:
            sent = await over_time(db, "sales_invoices", "issued_on", *month, sums={"n": "sum(total_minor - credited_minor)"}, where="organisation_id = %(o)s and kind = 'invoice' and status <> 'draft' and currency = %(m)s", o=org, m=m)
            paid = await over_time(db, "sales_payments p join sales_invoices i on i.id = p.invoice_id", "p.paid_on", *month, sums={"n": "sum(p.amount_minor)"}, where="p.organisation_id = %(o)s and i.currency = %(m)s", o=org, m=m)
            owed = await db.one("select coalesce(sum(total_minor - credited_minor - paid_minor), 0)::bigint as open, coalesce(sum(total_minor - credited_minor - paid_minor) filter (where due_on < current_date), 0)::bigint as late from sales_invoices where organisation_id = %(o)s and kind = 'invoice' and status = 'issued' and currency = %(m)s", o=org, m=m)
            out["sales"].append({"currency": m, **(owed or {}), "points": [{"day": a["day"], "sent": a["n"], "paid": b["n"]} for a, b in zip(sent, paid, strict=True)]})
    if await ctx.can(org, "network.request") and await ctx.on("messaging"):
        out["contacts"] = await db.one("select count(*) filter (where status = 'pending' and to_org = %(o)s) as waiting, count(*) filter (where status = 'accepted') as made from connections where %(o)s in (from_org, to_org)", o=org)
    return out

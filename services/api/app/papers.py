"""Papers the law asks for before an advert may be public. A company sends each one, a person confirms it, and only what that person confirmed is shown.
Transport, farming and extractives use the same steps. Each has its own two tables, made with the same columns, so a new line of work needs tables and one `Papers`."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from pydantic import StringConstraints

from .context import Ctx
from .db import Db
from .errors import conflict, invalid, not_found
from .notify import notify_org
from .routers.common import In, Reason, Short
from .routers.stories import _outsider

RULE = "left join trade_rules l on l.code = r.rule_code and l.active and l.check_again_on >= current_date"


class PaperIn(In):
    applies: bool = True
    details: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]
    number: Short | None = None
    valid_until: date | None = None
    file_id: UUID | None = None


class PaperReview(In):
    approve: bool
    note: Reason                           # the company reads this
    source: Short | None = None            # where the reviewer checked it, shown to the public
    confirmed_until: date | None = None
    version: datetime                      # the paper the reviewer looked at


@dataclass(frozen=True)
class Papers:
    table: str          # what companies sent
    asked: str          # what the law asks for
    about: str          # the columns of `asked` that say which work a paper is for
    name: str           # starts the audit actions, and is the page of the company under /orgs/{org}/

    async def confirmed(self, db: Db, org: UUID, needed: str = "true", **args: Any) -> list[dict[str, Any]]:
        """What a person confirmed. The number, the file and the company's own words stay private."""
        return await db.all(f"""select r.code, r.title, {self.about}, p.applies, p.source, p.reviewed_at::date as checked_on, p.confirmed_until, l.body as law, l.source_url from {self.table} p join {self.asked} r on r.code = p.requirement_code and r.active
            {RULE} where p.organisation_id = %(o)s and p.status = 'confirmed' and p.confirmed_until >= current_date and {needed} order by r.sort""", o=org, **args)  # noqa: S608

    async def needs(self, db: Db, org: UUID, country: str, docs: bool) -> list[dict[str, Any]]:
        """Every paper of this country, with how far this company is."""
        needs = await db.all(f"select r.code, {self.about}, r.title, r.ask, r.may_not_apply, l.title as rule, l.body as law, l.source_url from {self.asked} r {RULE} where r.active and r.country_code = %(c)s order by r.sort", c=country)  # noqa: S608
        papers = await db.all(f"select id, requirement_code, applies, details, number, valid_until, file_id, status, source, note, confirmed_until, confirmed_until < current_date as expired, created_at from {self.table} where organisation_id = %(o)s and status <> 'replaced' order by created_at desc", o=org)  # noqa: S608
        for n in needs:
            found = [p for p in papers if p["requirement_code"] == n["code"]]
            n["confirmed_until"] = next((p["confirmed_until"] for p in found if p["status"] == "confirmed" and not p["expired"]), None)
            n["waiting"] = any(p["status"] == "waiting" for p in found)
            # The newest one says most, but only people who may read documents see what it holds.
            n["paper"] = found[0] if docs and found else None
        return needs

    async def send(self, ctx: Ctx, org: UUID, country: str, code: str, body: PaperIn) -> dict[str, Any]:
        r = await ctx.db.one(f"select title, may_not_apply from {self.asked} where code = %(k)s and country_code = %(c)s and active", k=code, c=country)  # noqa: S608
        if not r:
            raise not_found("This paper")
        if not body.applies and not r["may_not_apply"]:
            raise invalid("applies", "Every company that does this work needs this paper.")
        if body.valid_until and body.valid_until < date.today():
            raise invalid("valid_until", "This date has passed. Send the new paper.")
        if body.file_id and not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s", f=body.file_id, o=org):
            raise not_found("This file")
        async with ctx.db.system() as db:
            # A paper that is still valid stays in force until we have looked at the new one.
            await db.run(f"""insert into {self.table} (organisation_id, requirement_code, applies, details, number, valid_until, file_id, created_by) values (%(o)s, %(k)s, %(a)s, %(d)s, %(n)s, %(v)s, %(f)s, %(u)s)
                on conflict (organisation_id, requirement_code) where status = 'waiting' do update set applies = excluded.applies, details = excluded.details, number = excluded.number, valid_until = excluded.valid_until, file_id = excluded.file_id, created_by = excluded.created_by, created_at = clock_timestamp()""",  # noqa: S608
                         o=org, k=code, a=body.applies, d=body.details, n=body.number, v=body.valid_until, f=body.file_id, u=ctx.uid)
        await ctx.audit(f"{self.name}.paper_sent", org=org, changes={"paper": code, "applies": body.applies})
        return {"ok": True}

    # ---------- Staff check them ----------
    async def queue(self, ctx: Ctx, status: str) -> list[dict[str, Any]]:
        await ctx.require_staff("verify.decide")
        async with ctx.db.system() as db:  # a company hands these papers in to be checked
            return await db.all(f"""select p.id, p.organisation_id, o.name as company, o.registration_number, o.verification_level, p.applies, p.details, p.number, p.valid_until, case when p.status = 'waiting' then p.file_id end as file_id, p.status, p.source, p.note, p.confirmed_until, p.created_at, p.reviewed_at,
                  r.title, {self.about}, r.how_to_check, l.title as rule, l.body as law, l.source_url, exists (select 1 from {self.table} x where x.organisation_id = p.organisation_id and x.requirement_code = p.requirement_code and x.status = 'confirmed' and x.confirmed_until >= current_date) as renewal
                from {self.table} p join organisations o on o.id = p.organisation_id and o.status = 'active' join {self.asked} r on r.code = p.requirement_code {RULE}
                where p.status = %(s)s and app.staff_in('verify.decide', o.country_code) order by case when p.status = 'waiting' then p.created_at end, p.reviewed_at desc limit 200""", s=status)  # noqa: S608

    async def review(self, ctx: Ctx, pid: UUID, body: PaperReview) -> dict[str, Any]:
        await ctx.require_staff("verify.decide")
        async with ctx.db.system() as db:
            p = await db.one(f"select p.*, r.title from {self.table} p join {self.asked} r on r.code = p.requirement_code where p.id = %(p)s and p.status in ('waiting','confirmed') and app.staff_in('verify.decide', app.org_country(p.organisation_id)) for update of p", p=pid)  # noqa: S608
            if not p or (body.approve and p["status"] != "waiting"):
                raise not_found("This paper")
            await _outsider(ctx, db, p["organisation_id"])
            if p["created_at"] != body.version:
                raise conflict("changed", "The company sent something new after you opened this. Load it again.")
            if body.approve:
                today = date.today()
                last = min(today + timedelta(days=366), p["valid_until"] or date.max)
                if not body.source:
                    raise invalid("source", "Name the register, office or website where you confirmed it.")
                if not body.confirmed_until or not today < body.confirmed_until <= last:
                    raise invalid("confirmed_until", f"Choose a day after today, up to {last:%d %B %Y}.")
                await db.run(f"update {self.table} set status = 'replaced' where organisation_id = %(o)s and requirement_code = %(k)s and status = 'confirmed'", o=p["organisation_id"], k=p["requirement_code"])  # noqa: S608
            await db.run(f"update {self.table} set status = %(s)s, note = %(n)s, source = %(w)s, confirmed_until = %(d)s, reviewed_by = %(u)s, reviewed_at = now() where id = %(p)s",  # noqa: S608
                         s="confirmed" if body.approve else "refused", n=body.note, w=body.source if body.approve else p["source"], d=body.confirmed_until if body.approve else None, u=ctx.uid, p=pid)
        await ctx.audit(f"{self.name}.paper_confirmed" if body.approve else f"{self.name}.paper_refused", org=p["organisation_id"], target=(f"{self.name}_paper", pid), reason=body.note)
        await notify_org(ctx.db, p["organisation_id"], "docs.manage", "verification", f"{'Confirmed' if body.approve else 'Please look at this paper again'}: {p['title']}", body.note, f"/orgs/{p['organisation_id']}/{self.name}")
        return {"ok": True}

    async def ending(self, db: Db) -> int:
        """Reminds a company 30 days before a confirmed paper ends, unless the new one is already with us."""
        n = 0
        for c in await db.all(f"""select p.id, p.organisation_id, p.confirmed_until, r.title from {self.table} p join {self.asked} r on r.code = p.requirement_code and r.active where p.status = 'confirmed' and p.confirmed_until between current_date and current_date + 30
              and not exists (select 1 from {self.table} w where w.organisation_id = p.organisation_id and w.requirement_code = p.requirement_code and w.status = 'waiting')"""):  # noqa: S608
            await notify_org(db, c["organisation_id"], "docs.manage", "verification", f"{c['title']}: confirmed until {c['confirmed_until']:%d %B %Y}", f"Send the new paper before that day, so your {self.name} adverts stay visible.", f"/orgs/{c['organisation_id']}/{self.name}", f"{self.name}:{c['id']}")
            n += 1
        return n


TRANSPORT = Papers("transport_papers", "transport_requirements", "r.mode, r.applies as needed_for", "transport")
FARMING = Papers("farm_papers", "farm_requirements", "r.produce", "farming")
EXTRACTIVES = Papers("extractives_papers", "extractives_requirements", "r.activities", "extractives")
EVERY = (TRANSPORT, FARMING, EXTRACTIVES)

"""Investors, incubators and accelerators run their own pages, businesses run their own case, and staff
check both sides. A result says which facts were checked. It is never a view on whether to invest."""
import json
import re
import secrets
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from .. import files
from ..context import Ctx, Public, User
from ..errors import conflict, forbidden, invalid, not_found
from ..notify import notify, notify_org
from .common import In, Page, Reason, Short, Size, Text, Url
from .network import _start_conversation

router = APIRouter(prefix="/investment", tags=["investment"])
desk = APIRouter(prefix="/desk/diligence", tags=["due diligence"])
RISKS = ("Afrivexis checks stated facts and introduces people. It does not judge whether an investment is sound, give advice, hold money or take part in any agreement. "
         "Many new businesses fail, and you could lose everything you put in. Get your own legal and financial advice before you agree to anything.")
STATEMENT = "These facts were checked on the date shown. This is not a recommendation to invest, borrow or join."
Stage = Literal["idea", "started", "trading", "growing", "established"]
Money = Literal["equity", "loan", "grant", "revenue_share", "trade_finance", "partnership"]
OPEN = "('waiting','in_progress','needs_information','second_review')"


async def rules(db: Any) -> dict[str, Any]:
    async with db.system():
        return await db.val("select value from system_settings where key = 'diligence_rules'")


async def open_check(db: Any, subject: str, sid: UUID, reason: str, facts: dict[str, Any]) -> UUID:
    """Copies the current checklist, so later edits to it never change a check already under way."""
    col = "investor_id" if subject == "investor" else "case_id"
    async with db.system():
        old = await db.val(f"select id from diligence_cases where {col} = %(i)s and status in {OPEN}", i=sid)  # noqa: S608
        if old:
            await db.run("update diligence_cases set facts = %(f)s, status = case when status = 'second_review' then 'in_progress' else status end where id = %(i)s", f=facts, i=old)
            await db.run("update diligence_items set result = null, checked_by = null, checked_at = null where diligence_id = %(i)s", i=old)  # changed facts are checked again
            return old
        row = await db.insert("diligence_cases", subject=subject, reason=reason, facts=facts, **{col: sid})
        await db.run("insert into diligence_items (diligence_id, title, guidance, required, sort) select %(d)s, title, guidance, required, sort from diligence_templates where subject = %(s)s and active order by sort", d=row["id"], s=subject)
        return row["id"]


async def checks(db: Any, subject: str, sid: UUID) -> dict[str, Any] | None:
    """What the public may see: which facts were confirmed and when. Never notes or sources of private papers."""
    col = "investor_id" if subject == "investor" else "case_id"
    async with db.system():
        c = await db.one(f"select id, decided_at::date as checked_on, expires_on from diligence_cases where {col} = %(i)s and status = 'passed' order by decided_at desc limit 1", i=sid)  # noqa: S608
        if c:
            c["confirmed"] = [r["title"] for r in await db.all("select title from diligence_items where diligence_id = %(c)s and result = 'confirmed' order by sort", c=c.pop("id"))]
            c["statement"] = STATEMENT
        return c


async def own_check(db: Any, subject: str, sid: UUID) -> dict[str, Any] | None:
    col = "investor_id" if subject == "investor" else "case_id"
    c = await db.one(f"select id, reason, status, message, outcome_note, created_at, decided_at, expires_on from diligence_cases where {col} = %(i)s order by created_at desc limit 1", i=sid)  # noqa: S608
    if c:
        c["items"] = await db.all("select id, title, required, owner_answer, result from diligence_items where diligence_id = %(c)s order by sort", c=c["id"])
    return c


async def change(ctx: Ctx, table: str, subject: str, row: dict[str, Any], everyday: dict[str, Any], facts: dict[str, Any]) -> bool:
    """Everyday details show at once. Key facts wait for a check once the page has passed one."""
    r = await rules(ctx.db)
    in_date = bool(row["check_expires_on"] and row["check_expires_on"] >= date.today())
    differs = json.loads(json.dumps(facts, default=str)) != json.loads(json.dumps(row["facts"], default=str))
    vals = dict(everyday)
    waiting = False
    if differs and in_date and r["recheck_key_facts"]:
        vals["new_facts"], waiting = facts, True
    else:
        vals |= {"facts": facts, "new_facts": None}
    async with ctx.db.system() as db:
        await db.update(table, {"id": row["id"]}, vals, "id")
        if waiting and facts != row["new_facts"]:
            await open_check(db, subject, row["id"], "key_facts_changed", facts)
        elif not waiting:
            col = "investor_id" if subject == "investor" else "case_id"
            if await db.val(f"select 1 from diligence_cases where {col} = %(i)s and status in {OPEN} and facts <> %(f)s", i=row["id"], f=facts):  # noqa: S608
                await open_check(db, subject, row["id"], "first_check", facts)
    return waiting


# ---------- Pages run by investors, funds, incubators and accelerators ----------
class PageFacts(In):
    legal_name: Short
    registration_number: str | None = None
    owners: str | None = None
    licence: str | None = None
    fund_size: str | None = None
    website: Url | None = None


class PageIn(In):
    organisation_id: UUID | None = None
    name: Short
    kind: Literal["individual", "angel_group", "fund", "corporate", "development_finance", "diaspora", "incubator", "accelerator"]
    about: Text
    offers: str | None = None
    how_to_apply: str | None = None
    apply_url: Url | None = None
    next_intake: date | None = None
    instruments: list[Literal["equity", "loan", "grant", "revenue_share", "trade_finance", "partnership", "training", "workspace", "mentoring"]] = []
    stages: list[Stage] = []
    country_codes: list[str] = []
    sector_ids: list[UUID] = []
    amount_min: float | None = None
    amount_max: float | None = None
    currency: str = "ZAR"
    open_to_coinvest: bool = False
    audience: Literal["public", "members"] = "members"
    facts: PageFacts
    understood_risks: bool = False


PUBLIC = "id, slug, name, kind, about, offers, how_to_apply, apply_url, next_intake, instruments, stages, country_codes, sector_ids, amount_min, amount_max, currency, open_to_coinvest, facts->>'website' as website, checked_on, check_expires_on"


@router.get("/directory")
async def directory(ctx: Public, kind: str | None = None, country: str | None = None, sector_id: UUID | None = None, stage: Stage | None = None, instrument: str | None = None, q: str | None = None, page: Page = 1, size: Size = 20):
    await ctx.feature("investor_directory")
    return await ctx.db.page(f"""select {PUBLIC}, count(*) over() as total_ from investor_profiles where published and check_expires_on >= current_date and (%(k)s::text is null or kind = %(k)s)
        and (%(c)s::text is null or cardinality(country_codes) = 0 or %(c)s = any(country_codes)) and (%(s)s::uuid is null or cardinality(sector_ids) = 0 or %(s)s = any(sector_ids)) and (%(st)s::text is null or cardinality(stages) = 0 or %(st)s = any(stages))
        and (%(i)s::text is null or %(i)s = any(instruments)) and (%(q)s::text is null or name || ' ' || about ilike '%%' || %(q)s || '%%') order by name""", page, size, k=kind, c=country, s=sector_id, st=stage, i=instrument, q=q)  # noqa: S608


@router.get("/directory/{slug}")
async def page_view(slug: str, ctx: Public):
    await ctx.feature("investor_directory")
    p = await ctx.db.one(f"select {PUBLIC}, facts->>'legal_name' as legal_name, facts->>'fund_size' as fund_size, facts->>'licence' as licence from investor_profiles where slug = %(s)s and published and check_expires_on >= current_date", s=slug)  # noqa: S608
    if not p:
        raise not_found("This page")
    p["checks"], p["risks"] = await checks(ctx.db, "investor", p["id"]), RISKS
    return p


@router.get("/pages")
async def my_pages(ctx: User):
    rows = await ctx.db.all("select i.*, o.name as organisation from investor_profiles i left join organisations o on o.id = i.organisation_id where app.runs_investor(i.id) order by i.created_at")
    for r in rows:
        r["check"] = await own_check(ctx.db, "investor", r["id"])
    return {"pages": rows, "rules": await rules(ctx.db), "risks": RISKS}


@router.put("/pages")
async def save_page(body: PageIn, ctx: User):
    await ctx.feature("investor_directory")
    if body.organisation_id:
        await ctx.require(body.organisation_id, "investment.manage")
        if body.kind not in ("individual", "diaspora") and await ctx.db.val("select kind from organisations where id = %(o)s", o=body.organisation_id) == "individual":
            raise invalid("kind", "This account is for one person. Open an account for the fund, incubator or accelerator.")
    elif not await ctx.db.val("select 1 from investor_profiles where user_id = %(u)s", u=ctx.uid):  # pages made before merchant accounts stay editable
        raise invalid("organisation_id", "Open a merchant account first. It is free, and you can open one as yourself.")
    if body.amount_max is not None and body.amount_max < (body.amount_min or 0):
        raise invalid("amount_max", "The highest amount must be more than the lowest.")
    everyday = body.model_dump(exclude={"facts", "understood_risks", "organisation_id", "kind"})
    facts = body.facts.model_dump() | {"kind": body.kind}
    async with ctx.db.system() as db:
        row = await db.one("select * from investor_profiles where organisation_id = %(o)s or (%(o)s::uuid is null and user_id = %(u)s)", o=body.organisation_id, u=ctx.uid)
        if not row:
            if not body.understood_risks:
                raise invalid("understood_risks", "Please confirm that you have read the risk note.")
            slug = f"{re.sub(r'[^a-z0-9]+', '-', body.name.lower()).strip('-')[:60] or 'page'}-{secrets.token_hex(2)}"
            row = await db.insert("investor_profiles", "id", slug=slug, kind=body.kind, facts=facts, organisation_id=body.organisation_id, user_id=None if body.organisation_id else ctx.uid, understood_risks_at=datetime.now(UTC), created_by=ctx.uid, **everyday)
            waiting = False
        else:
            waiting = await change(ctx, "investor_profiles", "investor", row, everyday, facts)
            if not waiting:
                await db.run("update investor_profiles set kind = %(k)s where id = %(i)s", k=body.kind, i=row["id"])
    await ctx.audit("investor_page.edited", org=body.organisation_id, target=("investor_page", row["id"]), changes={"key_facts_waiting": waiting})
    return {"id": row["id"], "key_facts_waiting": waiting}


async def _page(ctx: Ctx, pid: UUID) -> dict[str, Any]:
    p = await ctx.db.one("select * from investor_profiles where id = %(p)s and app.runs_investor(id)", p=pid)
    if not p:
        raise not_found("This page")
    return p


async def _ask(ctx: Ctx, subject: str, row: dict[str, Any]) -> dict[str, Any]:
    last = await own_check(ctx.db, subject, row["id"])
    if last and last["status"] not in ("passed", "not_passed"):
        raise conflict("already_waiting", "A check is already under way.")
    if row["check_expires_on"] and row["check_expires_on"] > date.today() + timedelta(days=60):
        raise conflict("still_valid", f"Your check is valid until {row['check_expires_on']:%d %B %Y}. You can renew it in the last 60 days.")
    did = await open_check(ctx.db, subject, row["id"], "renewal" if row["checked_on"] else "first_check", row["facts"])
    await ctx.audit("diligence.requested", org=row["organisation_id"], target=("diligence", did))
    return {"id": did}


def _in_date(row: dict[str, Any]) -> bool:
    return bool(row["check_expires_on"] and row["check_expires_on"] >= date.today())


class PublishIn(In):
    published: bool


async def _publish(ctx: Ctx, table: str, row: dict[str, Any], on: bool) -> dict[str, Any]:
    r = await rules(ctx.db)
    async with ctx.db.system() as db:
        if on and not _in_date(row):
            if r["check_before_publishing"]:
                raise conflict("check_needed", "This goes live after its first check. Ask for the check, then publish.")
            # With the rule switched off a page may go live unchecked, and it then shows no checks at all.
            await db.run(f"update {table} set check_expires_on = current_date + 365 where id = %(i)s", i=row["id"])  # noqa: S608
        await db.run(f"update {table} set published = %(p)s where id = %(i)s", p=on, i=row["id"])  # noqa: S608
    await ctx.audit("investment.published" if on else "investment.hidden", org=row["organisation_id"], target=(table, row["id"]))
    return {"published": on}


@router.post("/pages/{pid}/check", status_code=201)
async def ask_page_check(pid: UUID, ctx: User):
    return await _ask(ctx, "investor", await _page(ctx, pid))


@router.post("/pages/{pid}/publish")
async def publish_page(pid: UUID, body: PublishIn, ctx: User):
    return await _publish(ctx, "investor_profiles", await _page(ctx, pid), body.published)


# ---------- The business side ----------
class CaseFacts(In):
    owners: Short
    turnover_last_year: str | None = None
    employees: int | None = None
    existing_debt: str | None = None


class CaseIn(In):
    title: Short
    summary: Text
    use_of_funds: Text
    progress: str | None = None
    team: str | None = None
    risks: Text
    instruments: list[Money]
    stage: Stage
    amount_min: float
    amount_max: float | None = None
    currency: str = "ZAR"
    figures_private: bool = True
    facts: CaseFacts


async def _case(ctx: Ctx, org: UUID) -> dict[str, Any]:
    await ctx.feature("investment")
    await ctx.require(org, "investment.manage")
    c = await ctx.db.one("select * from investment_cases where organisation_id = %(o)s", o=org)
    if not c:
        raise not_found("An investment case")
    return c


@router.get("/organisations/{org}/case")
async def own_case(org: UUID, ctx: User):
    await ctx.feature("investment")
    await ctx.require(org, "investment.manage")
    c = await ctx.db.one("select * from investment_cases where organisation_id = %(o)s", o=org)
    if not c:
        return {"case": None, "interests": [], "matches": [], "rules": await rules(ctx.db), "risks": RISKS}
    c["check"] = await own_check(ctx.db, "business", c["id"])
    return {"case": c, "interests": await _interests(ctx, case=c["id"]), "matches": await _matches(ctx, c) if _in_date(c) else [], "rules": await rules(ctx.db), "risks": RISKS}


@router.put("/organisations/{org}/case")
async def save_case(org: UUID, body: CaseIn, ctx: User):
    await ctx.feature("investment")
    await ctx.require(org, "investment.manage")
    if not body.instruments:
        raise invalid("instruments", "Choose at least one kind of investment.")
    if body.amount_min <= 0 or (body.amount_max is not None and body.amount_max < body.amount_min):
        raise invalid("amount_min", "Check the amounts.")
    everyday, facts = body.model_dump(exclude={"facts"}), body.facts.model_dump()
    async with ctx.db.system() as db:
        row = await db.one("select * from investment_cases where organisation_id = %(o)s", o=org)
        waiting = await change(ctx, "investment_cases", "business", row, everyday, facts) if row else False
        if not row:
            row = await db.insert("investment_cases", organisation_id=org, created_by=ctx.uid, facts=facts, **everyday)
    await ctx.audit("investment_case.edited", org=org, target=("investment_case", row["id"]), changes={"key_facts_waiting": waiting})
    return {"id": row["id"], "key_facts_waiting": waiting}


@router.post("/organisations/{org}/case/check", status_code=201)
async def ask_case_check(org: UUID, ctx: User):
    return await _ask(ctx, "business", await _case(ctx, org))


@router.post("/organisations/{org}/case/publish")
async def publish_case(org: UUID, body: PublishIn, ctx: User):
    return await _publish(ctx, "investment_cases", await _case(ctx, org), body.published)


# ---------- Finding each other ----------
def fit(v: dict[str, Any], c: dict[str, Any]) -> dict[str, list[str]]:
    """Compares stated criteria. It says nothing about quality or return."""
    yes, no = [], []
    for name, wanted, ok in [("Sector", v["sector_ids"], bool(set(map(str, v["sector_ids"])) & set(map(str, c["sector_ids"])))), ("Country", v["country_codes"], c["country_code"] in v["country_codes"]),
                             ("Stage", v["stages"], c["stage"] in v["stages"]), ("Kind of support", v["instruments"], bool(set(v["instruments"]) & set(c["instruments"])))]:
        if wanted:
            (yes if ok else no).append(name)
    if v["amount_max"] is not None and v["currency"] == c["currency"]:
        (yes if c["amount_min"] <= v["amount_max"] and (c["amount_max"] or c["amount_min"]) >= (v["amount_min"] or 0) else no).append("Amount")
    return {"fits": yes, "does_not_fit": no}


SECTORS = "(select coalesce(array_agg(distinct x), '{}') from company_sectors k join sectors s on s.id = k.sector_id cross join lateral unnest(array[s.id, s.parent_id]) x where k.organisation_id = c.organisation_id and x is not null) as sector_ids"
CASES = f"select c.*, o.name as company, o.country_code, o.verification_level, p.slug, p.published as page_published, {SECTORS} from investment_cases c join organisations o on o.id = c.organisation_id and o.status = 'active' join company_profiles p on p.organisation_id = o.id where c.published and c.check_expires_on >= current_date"  # noqa: S608
CASE_KEYS = ("id", "title", "summary", "use_of_funds", "progress", "team", "risks", "instruments", "stage", "amount_min", "amount_max", "currency", "company", "country_code", "verification_level", "slug", "page_published", "sector_ids", "figures_private", "checked_on", "check_expires_on")


def show(c: dict[str, Any], unlocked: bool) -> dict[str, Any]:
    out = {k: c[k] for k in CASE_KEYS}
    if c["figures_private"] and not unlocked:
        out["amount_min"] = out["amount_max"] = None
    else:
        out["figures"] = {k: v for k, v in c["facts"].items() if k != "owners"}
    return out


async def _investor(ctx: Ctx, pid: UUID | None = None) -> dict[str, Any]:
    v = await ctx.db.one("select * from investor_profiles where app.runs_investor(id) and check_expires_on >= current_date and (%(p)s::uuid is null or id = %(p)s) order by created_at limit 1", p=pid)
    if not v:
        raise conflict("check_needed", "You can see businesses once your own investor page has passed its check.")
    return v


@router.get("/cases")
async def cases(ctx: User, page_id: UUID | None = None, sector_id: UUID | None = None, stage: Stage | None = None, instrument: Money | None = None, country: str | None = None, my_criteria: bool = False):
    await ctx.feature("investment")
    v = await _investor(ctx, page_id)
    async with ctx.db.system() as db:
        rows = await db.all(CASES + " and (%(s)s::text is null or c.stage = %(s)s) and (%(i)s::text is null or %(i)s = any(c.instruments)) and (%(c)s::text is null or o.country_code = %(c)s) order by c.checked_on desc limit 500", s=stage, i=instrument, c=country)
        met = {r["case_id"]: r for r in await db.all("select case_id, status, conversation_id from investment_interests where investor_id = %(v)s", v=v["id"])}
    out = []
    for c in rows:
        f = fit(v, c)
        if (sector_id and sector_id not in c["sector_ids"]) or (my_criteria and f["does_not_fit"]):
            continue
        m = met.get(c["id"])
        out.append({**show(c, bool(m and m["status"] == "accepted")), "fit": f, "contact": m})
    for c in out[:50]:
        c["checks"] = await checks(ctx.db, "business", c["id"])
    return {"items": sorted(out, key=lambda c: len(c["fit"]["does_not_fit"]))[:100], "risks": RISKS, "page_id": v["id"]}


async def _matches(ctx: Ctx, c: dict[str, Any]) -> list[dict[str, Any]]:
    async with ctx.db.system() as db:
        full = await db.one(CASES.replace("where c.published and c.check_expires_on >= current_date", "where c.id = %(i)s"), i=c["id"])
        found = await db.all(f"select {PUBLIC} from investor_profiles where published and app.org_active(organisation_id) and check_expires_on >= current_date and organisation_id is distinct from %(o)s", o=c["organisation_id"])  # noqa: S608
    assert full
    rows = [{**v, "fit": fit(v, full)} for v in found]
    return sorted((r for r in rows if len(r["fit"]["does_not_fit"]) <= 1), key=lambda r: len(r["fit"]["does_not_fit"]))[:30]


async def _interests(ctx: Ctx, case: UUID | None = None, investor: UUID | None = None) -> list[dict[str, Any]]:
    async with ctx.db.system() as db:
        return await db.all("""select i.id, i.started_by, i.message, i.status, i.outcome, i.conversation_id, i.created_at, i.investor_id, i.deck_sent_at, i.deck_opened_at, f.filename as deck, v.name as investor, v.slug as investor_slug, v.kind, c.title, o.name as company from investment_interests i
            join investor_profiles v on v.id = i.investor_id join investment_cases c on c.id = i.case_id join organisations o on o.id = c.organisation_id left join files f on f.id = i.deck_file_id where (i.case_id = %(c)s or i.investor_id = %(v)s) order by i.created_at desc""", c=case, v=investor)


@router.get("/pages/{pid}/contacts")
async def contacts(pid: UUID, ctx: User):
    return await _interests(ctx, investor=(await _page(ctx, pid))["id"])


class ContactIn(In):
    investor_id: UUID
    case_id: UUID
    message: Text


async def _tell(ctx: Ctx, v: dict[str, Any], title: str, body: str, link: str) -> None:
    if v["organisation_id"]:
        await notify_org(ctx.db, v["organisation_id"], "investment.manage", "connections", title, body, link)
    else:
        await notify(ctx.db, v["user_id"], "connections", title, body, link)


@router.post("/contacts", status_code=201)
async def contact(body: ContactIn, ctx: User):
    """Either side may write first. Both must have passed a check that is still in date."""
    await ctx.feature("investment")
    await ctx.limit("investment_contact", 10, 86400)
    async with ctx.db.system() as db:
        v = await db.one("select * from investor_profiles where id = %(v)s and check_expires_on >= current_date and app.org_active(organisation_id)", v=body.investor_id)
        c = await db.one("select * from investment_cases where id = %(c)s and check_expires_on >= current_date and published", c=body.case_id)
    if not v or not c:
        raise not_found("This page")
    investor_side = await ctx.db.val("select app.runs_investor(%(v)s)", v=v["id"])
    business_side = await ctx.can(c["organisation_id"], "investment.manage")
    if investor_side and business_side:
        raise forbidden("You run both sides of this introduction.")
    if not investor_side and not (business_side and v["published"]):
        raise not_found("This page")
    async with ctx.db.system() as db:
        row = await db.one("insert into investment_interests (case_id, investor_id, started_by, message, created_by) values (%(c)s, %(v)s, %(b)s, %(m)s, %(u)s) on conflict do nothing returning id", c=c["id"], v=v["id"], b="investor" if investor_side else "business", m=body.message, u=ctx.uid)
    if not row:
        raise conflict("already_asked", "You are already in touch, or waiting for an answer.")
    warn = "\nNever pay a fee to receive an investment."
    if investor_side:
        await notify_org(ctx.db, c["organisation_id"], "investment.manage", "connections", f"{v['name']} wants to talk to you", body.message[:500] + warn, f"/orgs/{c['organisation_id']}/investment")
    else:
        await _tell(ctx, v, f"A business wrote to you: {c['title']}", body.message[:500], "/investment")
    await ctx.audit("investment.contacted", org=c["organisation_id"], target=("investment_contact", row["id"]))
    return row


# ---------- Pitch decks ----------
class DeckIn(In):
    file_id: UUID
    investor_ids: list[UUID] = Field(min_length=1, max_length=10)
    message: Text


@router.post("/organisations/{org}/deck", status_code=201)
async def send_deck(org: UUID, body: DeckIn, ctx: User):
    """The business picks each investor itself, from those whose stated wishes match its case. Someone who said no is left in peace."""
    c = await _case(ctx, org)
    if not (c["published"] and _in_date(c)):
        raise conflict("check_needed", "You can send your pitch deck once your business case is checked and published.")
    if not await ctx.db.val("select 1 from files where id = %(f)s and organisation_id = %(o)s and purpose = 'pitch_deck'", f=body.file_id, o=org):
        raise not_found("This file")
    chosen, matches = set(body.investor_ids), {v["id"]: v for v in await _matches(ctx, c)}
    if chosen - matches.keys():
        raise invalid("investor_ids", "Choose investors from your list of matches.")
    if any([await ctx.db.val("select app.runs_investor(%(v)s)", v=v) for v in chosen]):
        raise forbidden("You run both sides of this introduction.")
    await ctx.limit("pitch_deck", 10, 86400)
    sent = []
    async with ctx.db.system() as db:
        for v in chosen:
            # A new contact, or a newer deck for someone who has not said no.
            if await db.val("""insert into investment_interests (case_id, investor_id, started_by, message, created_by, deck_file_id, deck_sent_at) values (%(c)s, %(v)s, 'business', %(m)s, %(u)s, %(f)s, now())
                on conflict (case_id, investor_id) do update set deck_file_id = excluded.deck_file_id, deck_sent_at = now(), deck_opened_at = null
                where investment_interests.status in ('pending','accepted') and investment_interests.deck_file_id is distinct from excluded.deck_file_id returning id""", c=c["id"], v=v, m=body.message, u=ctx.uid, f=body.file_id):
                sent.append(v)
        people = await db.all("select id, name, user_id, organisation_id from investor_profiles where id = any(%(v)s)", v=sent)
    for v in people:
        await _tell(ctx, v, f"A pitch deck for you: {c['title']}", body.message[:500], "/investment")
    await ctx.audit("investment.deck_sent", org=org, target=("investment_case", c["id"]), changes={"investors": len(sent)})
    return {"sent": len(sent), "skipped": [matches[v]["name"] for v in chosen if v not in sent]}


async def _deck(ctx: Ctx, iid: UUID) -> dict[str, Any]:
    await ctx.feature("investment")
    i = await ctx.db.one("select * from investment_interests where id = %(i)s and deck_file_id is not null", i=iid)
    if not i:
        raise not_found("This pitch deck")
    return i


@router.get("/contacts/{iid}/deck")
async def open_deck(iid: UUID, ctx: User):
    """The link lasts one minute. The business sees when the investor opened the deck for the first time, and the investor knows that."""
    i = await _deck(ctx, iid)
    investor = await ctx.db.val("select app.runs_investor(%(v)s)", v=i["investor_id"])
    if investor:
        await _investor(ctx, i["investor_id"])  # only while the investor's own check is in date
        if i["status"] not in ("pending", "accepted"):
            raise not_found("This pitch deck")
    async with ctx.db.system() as db:
        f = await db.one("select * from files where id = %(f)s", f=i["deck_file_id"])
    if not f:
        raise not_found("This pitch deck")
    async with ctx.db.away():
        url = await files.link(f)
    if investor:
        async with ctx.db.system() as db:
            await db.run("update investment_interests set deck_opened_at = coalesce(deck_opened_at, now()) where id = %(i)s", i=iid)
    await ctx.audit("file.opened", org=f["organisation_id"], target=("file", f["id"]))
    return {"url": url}


@router.delete("/contacts/{iid}/deck")
async def take_back_deck(iid: UUID, ctx: User):
    i = await _deck(ctx, iid)
    async with ctx.db.system() as db:
        org = await db.val("select organisation_id from investment_cases where id = %(c)s", c=i["case_id"])
    await ctx.require(org, "investment.manage")
    async with ctx.db.system() as db:
        await db.run("update investment_interests set deck_file_id = null, deck_sent_at = null, deck_opened_at = null where id = %(i)s", i=iid)
    await ctx.audit("investment.deck_taken_back", org=org, target=("investment_contact", iid))
    return {"ok": True}


class AnswerIn(In):
    answer: Literal["accepted", "declined"] | None = None
    outcome: Literal["no_result", "in_discussion", "agreement_reported"] | None = None


@router.post("/contacts/{iid}")
async def answer(iid: UUID, body: AnswerIn, ctx: User):
    i = await ctx.db.one("select * from investment_interests where id = %(i)s", i=iid)
    if not i:
        raise not_found("This message")
    async with ctx.db.system() as db:
        v, c = await db.one("select * from investor_profiles where id = %(v)s", v=i["investor_id"]), await db.one("select * from investment_cases where id = %(c)s", c=i["case_id"])
        assert v and c
    mine = "investor" if await ctx.db.val("select app.runs_investor(%(v)s)", v=v["id"]) else "business"
    conv = i["conversation_id"]
    async with ctx.db.system() as db:
        if body.answer:
            if i["status"] != "pending" or i["started_by"] == mine:
                raise conflict("not_yours", "Only the other side can answer this, once.")
            if body.answer == "accepted":
                conv = await _start_conversation(db, f"Investment: {c['title']}", [("organisation_id", c["organisation_id"]), ("organisation_id", v["organisation_id"]) if v["organisation_id"] else ("user_id", v["user_id"])])
            await db.run("update investment_interests set status = %(s)s, decided_at = now(), conversation_id = %(c)s where id = %(i)s", s=body.answer, c=conv, i=iid)
        if body.outcome:
            await db.run("update investment_interests set outcome = %(o)s where id = %(i)s and status = 'accepted'", o=body.outcome, i=iid)
    if body.answer:
        link = f"/messages/{conv}" if conv else "/investment"
        if mine == "business":
            await _tell(ctx, v, f"“{c['title']}” {body.answer} your message", "", link)
        else:
            await notify_org(ctx.db, c["organisation_id"], "investment.manage", "connections", f"{v['name']} {body.answer} your message", "", link if conv else f"/orgs/{c['organisation_id']}/investment")
    await ctx.audit("investment.answered", org=c["organisation_id"], target=("investment_contact", iid), changes=body.model_dump(exclude_none=True))
    return {"ok": True, "conversation_id": conv}


class OwnerAnswer(In):
    answer: Text


@router.put("/checks/{did}/items/{iid}")
async def owner_answer(did: UUID, iid: UUID, body: OwnerAnswer, ctx: User):
    """The owner says where proof can be found. Staff still check it themselves."""
    if not await ctx.db.val("select app.runs_diligence(%(d)s)", d=did):
        raise not_found("This check")
    async with ctx.db.system() as db:
        if not await db.run(f"update diligence_items i set owner_answer = %(a)s from diligence_cases d where i.id = %(i)s and i.diligence_id = %(d)s and d.id = i.diligence_id and d.status in {OPEN}", a=body.answer, i=iid, d=did):  # noqa: S608
            raise not_found("This item")
        await db.run("update diligence_cases set status = 'in_progress' where id = %(d)s and status = 'needs_information'", d=did)
    return {"ok": True}


# ---------- Due diligence desk ----------
@desk.get("")
async def queue(ctx: User):
    await ctx.require_staff("diligence.do")
    async with ctx.db.system() as db:
        return {"cases": await db.all("""select d.id, d.subject, d.reason, d.status, d.created_at, d.expires_on, coalesce(v.name, o.name) as name, l.display_name as lead, d.lead_user = %(u)s as mine,
              (select count(*) from diligence_items i where i.diligence_id = d.id) as items, (select count(*) from diligence_items i where i.diligence_id = d.id and i.result is not null) as done
            from diligence_cases d left join investor_profiles v on v.id = d.investor_id left join investment_cases c on c.id = d.case_id left join organisations o on o.id = c.organisation_id left join users l on l.id = d.lead_user
            order by d.status in ('passed','not_passed'), d.created_at limit 200""", u=ctx.uid),
                "checklist": await db.all("select * from diligence_templates order by subject, sort"), "rules": await db.val("select value from system_settings where key = 'diligence_rules'")}


@desk.get("/matches")
async def suggestions(ctx: User):
    """Pairs where both sides are checked and the stated criteria fit, so staff can bring them together."""
    await ctx.require_staff("diligence.do")
    async with ctx.db.system() as db:
        companies = await db.all(CASES)
        investors = await db.all("select * from investor_profiles where published and app.org_active(organisation_id) and check_expires_on >= current_date")
        met = {(r["case_id"], r["investor_id"]) for r in await db.all("select case_id, investor_id from investment_interests")}
    out = [{"case_id": c["id"], "investor_id": v["id"], "company": c["company"], "title": c["title"], "investor": v["name"], "fit": fit(v, c)} for c in companies for v in investors if (c["id"], v["id"]) not in met and v["organisation_id"] != c["organisation_id"]]
    return sorted((x for x in out if x["fit"]["fits"] and not x["fit"]["does_not_fit"]), key=lambda x: -len(x["fit"]["fits"]))[:100]


class SuggestIn(In):
    case_id: UUID
    investor_id: UUID


@desk.post("/matches")
async def suggest(body: SuggestIn, ctx: User):
    await ctx.require_staff("diligence.do")
    async with ctx.db.system() as db:
        c = await db.one("select c.*, o.name from investment_cases c join organisations o on o.id = c.organisation_id where c.id = %(c)s and c.published and c.check_expires_on >= current_date", c=body.case_id)
        v = await db.one("select * from investor_profiles where id = %(v)s and published and check_expires_on >= current_date and app.org_active(organisation_id)", v=body.investor_id)
    if not c or not v:
        raise not_found("This pair")
    await notify_org(ctx.db, c["organisation_id"], "investment.manage", "connections", f"You may want to talk to {v['name']}", "Their stated criteria fit your case. You decide whether to write. This is not a recommendation.", f"/orgs/{c['organisation_id']}/investment")
    await _tell(ctx, v, f"A business fits your criteria: {c['title']}", "You decide whether to write. This is not a recommendation.", "/investment")
    await ctx.audit("investment.suggested", org=c["organisation_id"], target=("investment_case", c["id"]), changes={"investor": v["id"]})
    return {"ok": True}


class RulesIn(In):
    check_before_publishing: bool
    recheck_key_facts: bool
    second_reviewer: bool
    valid_months: int


@desk.put("/rules")
async def set_rules(body: RulesIn, ctx: User):
    await ctx.require_staff("flags.manage")
    if not 1 <= body.valid_months <= 36:
        raise invalid("valid_months", "Choose between 1 and 36 months.")
    async with ctx.db.system() as db:
        await db.run("update system_settings set value = %(v)s, updated_by = %(u)s where key = 'diligence_rules'", v=body.model_dump(), u=ctx.uid)
    await ctx.audit("diligence.rules_changed", changes=body.model_dump())
    return {"ok": True}


class TemplateIn(In):
    subject: Literal["investor", "business"]
    title: Short
    guidance: Text
    required: bool = True
    active: bool = True
    sort: int = 50


@desk.post("/checklist", status_code=201)
async def add_template(body: TemplateIn, ctx: User):
    await ctx.require_staff("diligence.decide")
    row = await ctx.db.insert("diligence_templates", **body.model_dump())
    await ctx.audit("diligence.checklist_added", target=("diligence_template", row["id"]), changes={"title": body.title})
    return row


@desk.put("/checklist/{tid}")
async def edit_template(tid: UUID, body: TemplateIn, ctx: User):
    await ctx.require_staff("diligence.decide")
    if not await ctx.db.update("diligence_templates", {"id": tid}, body.model_dump(), "id"):
        raise not_found("This item")
    await ctx.audit("diligence.checklist_edited", target=("diligence_template", tid), changes=body.model_dump())
    return {"ok": True}


async def _get(ctx: Ctx, did: UUID) -> dict[str, Any]:
    d = await ctx.db.one("select * from diligence_cases where id = %(d)s", d=did)
    if not d:
        raise not_found("This check")
    return d


@desk.get("/{did}")
async def one(did: UUID, ctx: User):
    await ctx.require_staff("diligence.do")
    d = await _get(ctx, did)
    async with ctx.db.system() as db:
        d["items"] = await db.all("select i.*, u.display_name as checker from diligence_items i left join users u on u.id = i.checked_by where i.diligence_id = %(d)s order by i.sort", d=did)
        d["about"] = await db.one("select v.id, v.name, v.kind, v.about, v.facts as current_facts, o.name as organisation, o.registration_number from investor_profiles v left join organisations o on o.id = v.organisation_id where v.id = %(i)s", i=d["investor_id"]) if d["investor_id"] else \
            await db.one("select c.id, o.name, c.title, c.summary, c.amount_min, c.amount_max, c.currency, c.facts as current_facts, o.name as organisation, o.registration_number from investment_cases c join organisations o on o.id = c.organisation_id where c.id = %(i)s", i=d["case_id"])
    d["mine"], d["can_decide"] = d["lead_user"] == ctx.uid, d["status"] == "second_review" and d["lead_user"] != ctx.uid and await ctx.staff_can("diligence.decide")
    return d


async def _not_your_own(ctx: Ctx, d: dict[str, Any]) -> None:
    """Nobody on the team checks a page or a business that they are part of."""
    async with ctx.db.system() as db:
        if await db.val("""select 1 from investor_profiles v where v.id = %(v)s and v.user_id = %(u)s union all select 1 from organisation_members m where m.user_id = %(u)s and m.status = 'active'
              and m.organisation_id in (select organisation_id from investor_profiles where id = %(v)s union all select organisation_id from investment_cases where id = %(c)s)""", v=d["investor_id"], c=d["case_id"], u=ctx.uid):
            raise forbidden("You are linked to this page or business, so someone else must check it.")


@desk.post("/{did}/take")
async def take(did: UUID, ctx: User):
    await ctx.require_staff("diligence.do")
    await _not_your_own(ctx, await _get(ctx, did))
    async with ctx.db.system() as db:
        if not await db.run("update diligence_cases set lead_user = %(u)s, status = 'in_progress' where id = %(d)s and status in ('waiting','in_progress','needs_information')", u=ctx.uid, d=did):
            raise conflict("not_open", "This check is not open.")
    await ctx.audit("diligence.taken", target=("diligence", did))
    return {"ok": True}


class ResultIn(In):
    result: Literal["confirmed", "not_confirmed", "not_applicable"]
    source_checked: str | None = None
    note: str | None = None


async def _lead(ctx: Ctx, did: UUID) -> dict[str, Any]:
    await ctx.require_staff("diligence.do")
    d = await _get(ctx, did)
    if d["lead_user"] != ctx.uid or d["status"] not in ("in_progress", "needs_information"):
        raise forbidden("Take this check first.")
    return d


@desk.put("/{did}/items/{iid}")
async def record(did: UUID, iid: UUID, body: ResultIn, ctx: User):
    await _lead(ctx, did)
    if body.result == "confirmed" and not (body.source_checked or "").strip():
        raise invalid("source_checked", "Say which source you checked.")
    if body.result != "confirmed" and not (body.note or "").strip():
        raise invalid("note", "Give the reason.")
    async with ctx.db.system() as db:
        if not await db.update("diligence_items", {"id": iid, "diligence_id": did}, body.model_dump() | {"checked_by": ctx.uid, "checked_at": datetime.now(UTC)}, "id"):
            raise not_found("This item")
    await ctx.audit("diligence.item_checked", target=("diligence", did), changes={"item": iid, "result": body.result})
    return {"ok": True}


class MessageIn(In):
    message: Reason


async def _owner(ctx: Ctx, d: dict[str, Any], title: str, body: str) -> None:
    async with ctx.db.system() as db:
        v = await db.one("select * from investor_profiles where id = %(i)s", i=d["investor_id"]) if d["investor_id"] else None
        org = await db.val("select organisation_id from investment_cases where id = %(i)s", i=d["case_id"]) if d["case_id"] else None
    if v:
        await _tell(ctx, v, title, body, "/investment")
    elif org:
        await notify_org(ctx.db, org, "investment.manage", "verification", title, body, f"/orgs/{org}/investment")


@desk.post("/{did}/ask")
async def ask_owner(did: UUID, body: MessageIn, ctx: User):
    d = await _lead(ctx, did)
    async with ctx.db.system() as db:
        await db.run("update diligence_cases set status = 'needs_information', message = %(m)s where id = %(d)s", m=body.message, d=did)
    await _owner(ctx, d, "We need more information for your check", body.message)
    await ctx.audit("diligence.asked", target=("diligence", did))
    return {"ok": True}


class FinishIn(In):
    outcome: Literal["passed", "not_passed"]
    note: Reason


@desk.post("/{did}/finish")
async def finish(did: UUID, body: FinishIn, ctx: User):
    d = await _lead(ctx, did)
    items = await ctx.db.all("select title, required, result from diligence_items where diligence_id = %(d)s", d=did)
    if body.outcome == "passed" and not items:
        raise conflict("no_checklist", "This check has no checklist. Add items to the checklist first.")
    if body.outcome == "passed" and (left := [i["title"] for i in items if i["required"] and i["result"] not in ("confirmed", "not_applicable")]):
        raise conflict("items_open", "Still to confirm: " + ", ".join(left) + ".")
    if body.outcome == "passed" and (await rules(ctx.db))["second_reviewer"]:
        async with ctx.db.system() as db:
            await db.run("update diligence_cases set status = 'second_review', outcome_note = %(n)s where id = %(d)s", n=body.note, d=did)
        await ctx.audit("diligence.sent_for_second_review", target=("diligence", did), reason=body.note)
        return {"status": "second_review"}
    return await _close(ctx, d, body.outcome, body.note)


@desk.post("/{did}/decide")
async def second(did: UUID, body: FinishIn, ctx: User):
    await ctx.require_staff("diligence.decide")
    d = await _get(ctx, did)
    if d["status"] != "second_review":
        raise conflict("not_ready", "This check is not waiting for a second reviewer.")
    if d["lead_user"] == ctx.uid:
        raise forbidden("Someone other than the first reviewer must decide.")
    await _not_your_own(ctx, d)
    return await _close(ctx, d, body.outcome, body.note, second=ctx.uid)


async def _close(ctx: Ctx, d: dict[str, Any], outcome: str, note: str, second: UUID | None = None) -> dict[str, Any]:
    table, sid = ("investor_profiles", d["investor_id"]) if d["investor_id"] else ("investment_cases", d["case_id"])
    until = date.today() + timedelta(days=30 * (await rules(ctx.db))["valid_months"])
    async with ctx.db.system() as db:
        await db.run("update diligence_cases set status = %(s)s, outcome_note = %(n)s, second_user = %(u)s, decided_at = now(), expires_on = %(e)s where id = %(d)s", s=outcome, n=note, u=second, e=until if outcome == "passed" else None, d=d["id"])
        if outcome == "passed":
            await db.run(f"update {table} set facts = %(f)s, new_facts = null, checked_on = current_date, check_expires_on = %(e)s where id = %(i)s", f=d["facts"], e=until, i=sid)  # noqa: S608
            if d["investor_id"] and d["facts"].get("kind"):
                await db.run("update investor_profiles set kind = %(k)s where id = %(i)s", k=d["facts"]["kind"], i=sid)
        elif d["reason"] == "key_facts_changed":
            await db.run(f"update {table} set new_facts = null where id = %(i)s", i=sid)  # noqa: S608 - the page keeps the facts that were checked before
        else:
            await db.run(f"update {table} set published = false, check_expires_on = null where id = %(i)s", i=sid)  # noqa: S608
    await _owner(ctx, d, "Your check is complete" if outcome == "passed" else "Your check was not passed", note)
    await ctx.audit(f"diligence.{outcome}", target=("diligence", d["id"]), changes={"subject": d["subject"], "lead": d["lead_user"]}, reason=note)
    return {"status": outcome}

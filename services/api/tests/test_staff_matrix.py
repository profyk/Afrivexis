"""Every staff page, for every staff role: open to the roles that hold the permission, closed to everyone else."""
import pytest

from app.db import transaction

from .conftest import Person, organisation, sign_up, staff

DESKS = {
    "/admin/users": {"users.find"}, "/admin/organisations": {"orgs.find"}, "/admin/cases": {"cases.read", "institutions.approve"}, "/admin/reviews": {"content.publish"}, "/admin/flags": {"flags.manage"}, "/admin/pricing": {"plans.manage"},
    "/admin/sponsored": {"sponsor.manage"}, "/admin/audit": {"audit.read"}, "/admin/health": {"integrations.read"}, "/admin/staff": {"workforce.read"}, "/admin/tasks": {"workforce.read"}, "/admin/partners": {"partners.manage"},
    "/admin/dashboard": {"dashboard.read"}, "/admin/insights": {"dashboard.read"}, "/research/opportunities": {"opps.edit"}, "/research/sources": {"sources.edit", "opps.edit"}, "/research/register": {"sources.edit", "sources.confirm"}, "/research/register/items": {"sources.edit", "sources.confirm"}, "/research/reports": {"corrections.handle", "reports.handle"}, "/research/verification": {"verify.decide"},
    "/desk/content": {"content.edit"}, "/desk/site/fields": {"site.edit"}, "/desk/site/inbox": {"inbox.handle"}, "/desk/compliance": {"compliance.manage", "legal.publish"}, "/desk/diligence": {"diligence.do"},
    "/desk/campaigns": {"content.publish"}, "/desk/products": {"content.publish"}, "/admin/seller-countries": {"country.manage"}, "/desk/trade": {"rules.manage"}, "/admin/industries": {"taxonomy.edit", "rules.manage"}, "/desk/gaps": {"gaps.edit"}, "/desk/transport": {"verify.decide"}, "/desk/farming": {"verify.decide"}, "/desk/extractives": {"verify.decide"}, "/desk/minerals": {"content.publish"}, "/desk/credit": {"credit.handle"}, "/desk/extractives/adverts": {"verify.decide"}, "/desk/results": {"impact.record"}, "/desk/safety": {"reports.handle"}, "/desk/projects": {"projects.check"}, "/desk/showcases": {"content.publish"}, "/impact/observations": {"impact.record"},
    "/admin/offices": {"workforce.read"}, "/admin/announcements": {"workforce.read"}, "/admin/roles": {"workforce.read"}, "/admin/regions": {"office.dashboard"}, "/admin/security": {"security.read"}, "/admin/access-review": {"staff.manage", "audit.read"}, "/admin/staff-invitations": {"staff.manage", "staff.invite"},
    "/admin/finance": {"finance.read"}, "/admin/finance/subscriptions": {"finance.read"}, "/admin/invoices": {"finance.read"}, "/admin/payments": {"finance.read"}, "/admin/invoices/company": {"finance.read", "billing.details"}, "/desk/support": {"tickets.handle", "tickets.billing", "compliance.manage"}, "/desk/support/replies": {"tickets.handle", "tickets.billing", "tickets.manage"},
    "/desk/support/settings": {"tickets.manage"}, "/desk/support/results": {"tickets.manage"}, "/desk/email": {"email.manage"}, "/desk/email/log": {"email.manage"},
}
ROLES = ["super_admin", "researcher", "reviewer", "content_editor", "moderator", "support", "regional_manager", "partnerships_manager", "diligence_analyst", "compliance_officer", "auditor",
         "chief_executive", "operations_manager", "country_manager", "people_manager", "finance_manager", "support_manager", "trade_officer", "privacy_officer", "government_relations", "commercial_manager", "communications_manager", "technical_admin", "data_analyst", "verification_officer", "fraud_officer", "learning_manager"]


@pytest.mark.parametrize("role", ROLES)
async def test_role_opens_only_its_own_desks(role):
    p = await staff(role)
    async with transaction() as db:
        holds = {r["permission_code"] for r in await db.all("select permission_code from role_permissions where role_code = %(r)s", r=role)}
    for path, needs in DESKS.items():
        got = (await p.call("GET", path)).status_code
        assert got == (200 if needs & holds else 403), f"{role} {path}: {got}"


async def test_members_and_visitors_see_no_desk():
    p = await sign_up()
    for path in DESKS:
        assert (await p.call("GET", path)).status_code == 404, path  # staff pages stay hidden from members
        assert (await Person().call("GET", path)).status_code == 401, path


async def test_sitemap_lists_public_pages_only(anon):
    assert (await anon.get("/meta/sitemap"))["content"] >= 1
    assert all(r["path"].startswith("/") for r in await anon.get("/meta/sitemap/content"))


async def test_reviewer_finds_and_reads_a_waiting_company_check():
    owner, reviewer = await sign_up(), await staff("reviewer")
    org = await organisation(owner, "Waiting Works")
    await owner.post(f"/organisations/{org}/verification", {"level": 1, "statement": "Call us"})
    case = next(c for c in await reviewer.get("/research/verification") if c["organisation_id"] == org)
    assert case["name"] == "Waiting Works"
    assert (await reviewer.get(f"/research/verification/{case['id']}"))["name"] == "Waiting Works"


async def test_request_limits_count_sessions_and_let_the_website_server_through(anon, monkeypatch):
    from app.config import settings
    s = settings()
    monkeypatch.setattr(s, "requests_per_address", 5)
    monkeypatch.setattr(s, "requests_per_session", 3)
    monkeypatch.setattr(s, "web_server_key", "web-key")
    for _ in range(8):
        await anon.get("/languages", headers={"x-web-server-key": "web-key"})
    p = await sign_up()
    token = {"authorization": f"Bearer {p.token()}"}
    codes = [(await anon.call("GET", "/languages", headers=token)).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert (await anon.call("GET", "/languages", headers={"x-web-server-key": "wrong"})).status_code == 200
    assert (await anon.call("GET", "/languages")).status_code == 429

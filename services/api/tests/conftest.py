"""Tests run against a real local Supabase database, so row-level security is really exercised."""
import os
import time
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

os.environ.setdefault("ENVIRONMENT", "test")
if os.environ.get("TEST_DATABASE_URL"):  # keeps demo records out of reach, because tests erase what they find
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")
os.environ.setdefault("SUPABASE_JWT_SECRET", "super-secret-jwt-token-with-at-least-32-characters-long")  # the public local default
if urlsplit(os.environ["DATABASE_URL"]).hostname not in ("127.0.0.1", "localhost"):
    raise SystemExit("Tests erase data, so they only run against a database on this computer.")

import httpx
import jwt
import pytest

from app import kept, ratelimit
from app.config import settings
from app.db import close_pool, open_pool, transaction
from app.main import app

KEEP = {"match_words", "feed_topics", "feed_rules", "country_config", "country_regions", "sectors", "permissions", "roles", "role_permissions", "journey_steps", "metric_definitions", "subscription_plans", "plan_entitlements", "service_fees", "feature_flags", "groups", "sector_fields", "readiness_items", "ui_languages",
        "data_sources", "source_sites", "system_settings", "site_fields", "site_changes", "legal_documents", "diligence_templates", "compliance_register", "articles", "article_sources", "access_areas", "billing_details", "email_templates", "support_replies", "trade_areas", "trade_area_members", "trade_rules", "transport_requirements", "sector_facts", "sector_links", "sector_tools", "farm_requirements", "extractives_requirements", "minerals", "mineral_places", "gaps", "gap_facts"}


@pytest.fixture(scope="session", autouse=True)
async def database():
    await open_pool()
    async with transaction() as db:
        await db.run("set local session_replication_role = replica")
        for t, c in (("feature_flags", "updated_by"), ("data_sources", "added_by"), ("data_sources", "confirmed_by"), ("system_settings", "updated_by"), ("compliance_register", "owner_user"), ("readiness_items", "checked_by"), ("ui_languages", "checked_by"), ("email_templates", "updated_by"), ("billing_details", "updated_by"), ("support_replies", "created_by"), ("trade_areas", "updated_by"), ("trade_rules", "updated_by"), ("minerals", "updated_by"), ("sector_facts", "updated_by"), ("gaps", "updated_by"), ("gap_facts", "updated_by")):
            await db.run(f"update {t} set {c} = null")
        for r in await db.all("select tablename from pg_tables where schemaname = 'app'"):
            if r["tablename"] not in KEEP:
                await db.run(f"delete from app.{r['tablename']}")
        await db.run("delete from roles where not built_in")
        await db.run("delete from auth.users")
        await db.run("delete from articles where author_id is not null")
        await db.run("delete from site_changes where author_id is not null")
        await db.run("update site_changes set status = 'published' where status = 'replaced'")
        await db.run("update site_fields f set value = c.value from site_changes c where c.key = f.key")
        await db.run("""update system_settings set value = '{"terms": "draft-1", "privacy": "draft-1"}' where key = 'legal_versions'""")
        await db.run("update system_settings set value = '{}' where key = 'legal_required'")
        await db.run("update feature_flags set staff_preview = false, enabled = key not in ('institutions_wait_for_approval', 'billing', 'sponsorship')")
        await db.run("update billing_details set legal_name = null, registration_number = null, address = null, vat_number = null, bank_name = null, bank_account_name = null, bank_account_number = null, bank_branch_code = null, bank_swift = null, note = null, payment_days = 7")
        await db.run("delete from trade_rules where code like 'added_%%'")
        await db.run("delete from sector_facts where code like 'added_%%'")
        await db.run("delete from gaps where slug like 'test-%%'")
        await db.run("update data_sources set import_enabled = false, state = 'waiting', confirmed_at = null, confirm_again_on = null, last_success_at = null, last_failure_at = null")
        await db.run("delete from data_sources where code like 'test_%%'")
        await db.run("""update system_settings set value = '{"only_confirmed": false}' where key = 'source_rule'""")
    yield
    await close_pool()


@pytest.fixture(autouse=True)
def fresh_limits():
    ratelimit.reset()
    kept.reset()


class Person:
    def __init__(self, uid: str | None = None, email: str = "", aal: str = "aal1", signed_in_ago: int = 0):
        self.id, self.email, self.aal, self.ago = uid, email, aal, signed_in_ago
        self.session = str(uuid.uuid5(uuid.NAMESPACE_URL, uid)) if uid else ""  # the device made by sign_up
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test")

    def token(self, **extra) -> str:
        now = int(time.time())
        return jwt.encode({"sub": self.id, "aud": "authenticated", "iss": f"{settings().supabase_url}/auth/v1", "exp": now + 3600, "aal": self.aal, "session_id": self.session,
                           "amr": [{"method": "password", "timestamp": now - self.ago}], **extra}, settings().supabase_jwt_secret, algorithm="HS256")

    async def call(self, method: str, path: str, body=None, ok: int | None = None, **kw):
        headers = {**({"authorization": f"Bearer {self.token()}"} if self.id else {}), **kw.pop("headers", {})}
        r = await self.http.request(method, path if path.startswith(("/api", "/web", "/health", "/ready")) else f"/api/v1{path}", json=body, headers=headers, **kw)
        if ok:
            assert r.status_code == ok, f"{method} {path}: {r.status_code} {r.text}"
            return r.json()
        return r

    async def get(self, path, ok=200, **kw):
        return await self.call("GET", path, ok=ok, **kw)

    async def post(self, path, body=None, ok=None, **kw):
        r = await self.call("POST", path, body if body is not None else {}, **kw)
        assert r.status_code == ok if ok else r.status_code < 300, f"POST {path}: {r.status_code} {r.text}"
        return r.json()

    async def put(self, path, body=None, ok=200, **kw):
        return await self.call("PUT", path, body if body is not None else {}, ok=ok, **kw)

    async def patch(self, path, body=None, ok=200):
        return await self.call("PATCH", path, body or {}, ok=ok)

    async def delete(self, path, ok=200):
        return await self.call("DELETE", path, ok=ok)


async def sign_up(name: str = "Test Person", *, confirmed: bool = True, meta: dict | None = None, **kw) -> Person:
    uid, email = str(uuid.uuid4()), f"{uuid.uuid4().hex[:10]}@example.com"
    data = meta if meta is not None else {"display_name": name, "adult": True, "accepted_terms": await legal("terms"), "country": "ZA"}
    async with transaction() as db:
        await db.run("insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, raw_user_meta_data, created_at, updated_at) values (%(i)s, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', %(e)s, %(c)s, %(m)s, now(), now())",
                     i=uid, e=email, c=datetime.now(UTC) if confirmed else None, m=data)
    return await signed_in(Person(uid, email, **kw))


async def signed_in(p: Person) -> Person:
    """Supabase keeps a record of each device, and a token only works while that record exists."""
    async with transaction() as db:
        await db.run("insert into auth.sessions (id, user_id, created_at, updated_at) values (%(s)s, %(u)s, now(), now())", s=p.session, u=p.id)
    return p


async def legal(slug: str) -> str:
    async with transaction() as db:
        return (await db.val("select value from system_settings where key = 'legal_versions'"))[slug]


async def staff(*roles: str, office: str | None = None, aal: str = "aal2", person: Person | None = None) -> Person:
    p = person or await sign_up(f"Staff {roles[0]}", aal=aal)
    await p.get("/me")
    async with transaction() as db:
        await db.run("update users set account_kind = 'staff' where id = %(u)s", u=p.id)
        if "super_admin" in roles:  # there is only one owner, so each test's owner takes over from the last
            await db.run("update staff_roles set ended_at = now() where role_code = 'super_admin' and ended_at is null")
        for r in roles:
            await db.insert("staff_roles", user_id=p.id, role_code=r, office_id=office)
        await db.insert("staff_profiles", "user_id", user_id=p.id, job_title=roles[0], office_id=office)
    return p


async def organisation(owner: Person, name: str | None = None, **kw) -> str:
    body = {"name": name or f"Company {uuid.uuid4().hex[:6]}", "kind": "registered", "country_code": "ZA", "buys": True, "supplies": True, **kw}
    return (await owner.post("/organisations", body))["id"]


async def member(owner: Person, org: str, *roles: str) -> Person:
    p = await sign_up(f"Member {roles[0]}")
    await p.get("/me")
    async with transaction() as db:  # places are limited on the free plan, and that rule has its own test
        m = await db.insert("organisation_members", organisation_id=org, user_id=p.id)
        for r in roles:
            await db.run("insert into member_roles values (%(m)s, %(r)s)", m=m["id"], r=r)
    return p


async def staff_in_a_business(org: str, p: Person) -> None:
    """The database refuses this. The tests do it anyway, to prove that nobody could check their own business even then."""
    async with transaction() as db:
        await db.run("alter table organisation_members disable trigger admin_stays_apart")
        await db.insert("organisation_members", organisation_id=org, user_id=p.id)
        await db.run("alter table organisation_members enable trigger admin_stays_apart")


async def grant(org: str, plan: str) -> None:
    async with transaction() as db:
        await db.insert("subscriptions", organisation_id=org, plan_code=plan, note="test")


def soon(days: float = 10) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


async def source(code: str = "official_site") -> str:
    async with transaction() as db:
        return str(await db.val("select id from data_sources where code = %(c)s", c=code))


async def listing(researcher: Person, reviewer: Person | None = None, **kw) -> str:
    body = {"category": "procurement", "type": "tender", "title": f"Supply of office chairs {uuid.uuid4().hex[:6]}", "description": "Supply and delivery of ergonomic office chairs.", "buyer_name": "Example Municipality", "country_code": "ZA", "closes_at": soon(),
            "source_id": await source(), "source_url": "https://example.org/notice", **kw}
    oid = (await researcher.post("/research/opportunities", body))["id"]
    if reviewer:
        await reviewer.post(f"/research/opportunities/{oid}/status", {"status": "verified_active", "note": "Checked against the notice", "source_opened": True, "dates_checked": True})
    return oid


@pytest.fixture
async def anon():
    return Person()


async def sql(q: str, **p):
    async with transaction() as db:
        return await db.all(q, **p)

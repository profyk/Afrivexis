"""Rules that protect everyone at once. They read the database's own catalogue, so a new table cannot forget them."""
import httpx
import pytest

from app.config import settings
from app.db import transaction
from app.main import app


async def test_every_table_is_behind_row_level_security():
    async with transaction() as db:
        assert not await db.all("select relname from pg_class c join pg_namespace n on n.oid = relnamespace where nspname in ('app','public') and relkind in ('r','p') and not relrowsecurity")
        assert not await db.val("select count(*) from information_schema.role_table_grants where table_schema = 'app' and grantee in ('anon','authenticated','PUBLIC')")
        assert not await db.val("select has_schema_privilege('anon','app','usage') or has_schema_privilege('authenticated','app','usage')")
        assert await db.all("select id, allowed_mime_types from storage.buckets where public") == [{"id": "media", "allowed_mime_types": ["image/webp"]}]  # only pictures we drew ourselves
        assert not await db.all("select policyname from pg_policies where schemaname = 'storage'")  # so nobody can list or change what is stored


async def test_functions_with_extra_rights_fix_their_search_path():
    async with transaction() as db:
        assert not await db.all("select proname from pg_proc p join pg_namespace n on n.oid = pronamespace where prosecdef and nspname in ('app','public') and not exists (select 1 from unnest(coalesce(proconfig, '{}')) x where x like 'search_path=%')")


async def test_request_role_has_no_way_around_the_rules_and_cannot_rewrite_history():
    async with transaction() as db:
        assert await db.one("select rolsuper, rolbypassrls, rolcanlogin from pg_roles where rolname = 'app_user'") == {"rolsuper": False, "rolbypassrls": False, "rolcanlogin": False}
        assert not await db.val("select has_table_privilege('app_user','app.audit_logs','update') or has_table_privilege('app_user','app.audit_logs','delete')")


@pytest.fixture
async def visitor():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as c:
        yield c


async def test_only_good_public_answers_may_be_kept_by_shared_caches(visitor):
    ok, refused = await visitor.get("/api/v1/meta"), await visitor.get("/api/v1/me")
    assert ok.headers["cache-control"].startswith("public") and "authorization" in ok.headers["vary"].lower()
    assert refused.status_code == 401 and refused.headers["cache-control"] == "no-store"


async def test_unknown_websites_get_no_permission_to_read_answers(visitor):
    r = await visitor.get("/api/v1/meta", headers={"origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


async def test_staff_tools_answer_browsers_only_at_the_admin_address(visitor, monkeypatch):
    async def ask(path: str, origin: str | None) -> str:
        return (await visitor.get(path, headers={"origin": origin} if origin else {})).json().get("error", {}).get("code", "")
    assert await ask("/api/v1/admin/dashboard", "https://www.example.org") == "sign_in_required"  # nothing set, as on a developer's computer
    monkeypatch.setattr(settings(), "admin_url", "https://admin.example.org")
    for path in ("/api/v1/admin/dashboard", "/api/v1/desk/compliance", "/api/v1/research/opportunities"):
        assert await ask(path, "https://www.example.org") == "wrong_address"
        assert await ask(path, "https://admin.example.org") == "sign_in_required" == await ask(path, None)
    assert await ask("/api/v1/meta", "https://www.example.org") == ""


async def test_a_body_without_a_stated_length_is_still_limited(visitor):
    async def endless():
        for _ in range(14):
            yield b"x" * 1024 * 1024
    r = await visitor.post("/api/v1/site/contact", content=endless(), headers={"content-type": "application/json"})
    assert r.status_code in (400, 413)


async def test_search_never_shows_unpublished_records_although_it_reads_past_row_level_security():
    """Every combination of filters keeps the public condition."""
    from app.search import OppFilters, where
    for status in ("open", "verified", "closed", "all"):
        for q in (None, "desks"):
            assert where(OppFilters(status=status, q=q))[0].startswith("app.opp_public(o.status) and") or (status == "all" and not q)
            assert "app.opp_public(o.status)" in where(OppFilters(status=status, q=q))[0]


async def test_company_search_words_follow_every_change():
    async with transaction() as db:
        await db.run("set local session_replication_role = origin")
        u = await db.val("insert into auth.users (id, email) values (gen_random_uuid(), 'words@demo.test') returning id")
        await db.run("insert into users (id, display_name, email) values (%(u)s, 'Demo', 'words@demo.test')", u=u)
        o = await db.val("insert into organisations (name, kind, country_code, created_by) values ('Demo Baobab', 'registered', 'ZA', %(u)s) returning id", u=u)
        await db.run("insert into company_profiles (organisation_id, slug, tagline) values (%(o)s, 'demo-baobab', 'Honey') on conflict (organisation_id) do update set tagline = 'Honey'", o=o)

        async def finds(word: str) -> bool:
            return bool(await db.val("select 1 from company_profiles where organisation_id = %(o)s and search @@ websearch_to_tsquery('english', %(w)s)", o=o, w=word))
        assert await finds("baobab honey")
        f = await db.val("insert into company_offerings (organisation_id, kind, name, is_public) values (%(o)s, 'product', 'Beeswax candles', true) returning id", o=o)
        assert await finds("candles")
        await db.run("delete from company_offerings where id = %(f)s", f=f)
        await db.run("update organisations set name = 'Demo Marula' where id = %(o)s", o=o)
        assert await finds("marula") and not await finds("candles") and not await finds("baobab")
        await db.run("delete from company_profiles where organisation_id = %(o)s", o=o)
        await db.run("delete from organisations where id = %(o)s", o=o)
        await db.run("delete from auth.users where id = %(u)s", u=u)

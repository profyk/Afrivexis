"""An admin account runs Afrivexis and does nothing else."""
import re
import uuid

import psycopg
import pytest

from app.context import _ADMIN_MAY
from app.db import transaction
from app.main import app

from .conftest import grant, organisation, sign_up, sql, staff

ORG = {"name": "Side business", "kind": "registered", "country_code": "ZA"}


async def test_an_admin_account_cannot_be_used_as_a_customer():
    for who in (await staff("super_admin"), await staff("support")):
        for method, path, body in (("POST", "/organisations", ORG), ("POST", "/me/plan/checkout", {}), ("PUT", "/investment/pages", {}), ("POST", "/people-connections", {}),
                                   ("POST", "/opportunities/searches", {"name": "x", "filters": {}, "frequency": "daily"}), ("POST", "/invitations/answer", {"accept": True})):
            r = await who.call(method, path, body)
            assert (r.status_code, r.json()["error"]["code"]) == (403, "admin_account_only"), path
        assert (await who.patch("/me", {"low_data": True}))["profile"]["low_data"] is True  # its own settings stay open
        assert (await who.get("/me"))["organisations"] == []


async def test_the_database_keeps_admins_and_businesses_apart():
    boss, owner = await staff("super_admin"), await sign_up()
    org = await organisation(owner)
    with pytest.raises(psycopg.errors.RaiseException, match="admin_account_only"):
        await sql("insert into organisation_members (organisation_id, user_id) values (%(o)s, %(u)s) returning id", o=org, u=boss.id)
    with pytest.raises(psycopg.errors.RaiseException, match="admin_account_only"):
        await sql("update users set account_kind = 'staff' where id = %(u)s returning id", u=owner.id)
    assert (await sql("select account_kind from users where id = %(u)s", u=owner.id))[0]["account_kind"] == "customer"


async def test_someone_who_asked_to_join_a_business_and_became_an_admin_is_not_let_in():
    owner, boss = await sign_up(), await staff("super_admin")
    org = await organisation(owner)
    j = (await sql("insert into join_requests (organisation_id, user_id) values (%(o)s, %(u)s) returning id", o=org, u=boss.id))[0]["id"]
    r = await owner.call("POST", f"/organisations/{org}/join-requests/{j}", {"approve": True, "roles": ["readonly"]})
    assert (r.status_code, r.json()["error"]["code"]) == (409, "admin_account_only")


def test_customer_actions_are_closed_to_admins_and_staff_tools_are_open():
    """New customer actions are closed by themselves. This lists what is open, so a change here is a decision."""
    changes = {re.sub(r"\{[^}]+\}", "x", p) for p, ways in app.openapi()["paths"].items() if {"post", "put", "patch", "delete"} & set(ways)}
    outside = {p for p in changes if _ADMIN_MAY.match(p)} - {p for p in changes if re.match(r"/api/v1/(admin|desk|research|staff-invitations|support|me)(/|$)", p)}
    assert outside == {"/api/v1/impact/observations", "/api/v1/impact/observations/x/verify", "/api/v1/investment/checks/x/items/x", "/api/v1/results/x/check",
                       "/api/v1/events", "/api/v1/events/x/status", "/api/v1/events/x/attendance"}


def _tools():
    """Every staff tool in the API, with a made-up id where one is needed."""
    return [(way.upper(), re.sub(r"\{[^}]+\}", str(uuid.uuid4()), p.removeprefix("/api/v1"))) for p, ways in app.openapi()["paths"].items()
            if re.match(r"/api/v1/(admin|desk|research)/", p) for way in ways if way in ("get", "post", "put", "patch", "delete")]


async def test_a_member_of_staff_without_a_role_gets_nothing_from_any_tool():
    p = await staff("support")
    await sql("update staff_roles set ended_at = now() where user_id = %(u)s returning id", u=p.id)
    tools = _tools()
    assert len(tools) > 150
    for method, path in tools:
        code = (await p.call(method, path, None if method in ("GET", "DELETE") else {})).status_code
        assert code in (403, 404, 422), f"{method} {path}: {code}"  # 422: the form was empty, and nothing was read or saved


MONEY = re.compile(r"/admin/(finance|invoices|payments|pricing|plans|refunds|subscriptions)(/|$)")
MONEY_ROLES = {"super_admin", "chief_executive", "finance_manager"}


async def test_only_the_money_roles_reach_money():
    org = await organisation(await sign_up())
    await grant(org, "business")
    money = [(m, p) for m, p in _tools() if MONEY.match(p)]
    assert len(money) >= 10
    roles = {r["code"] for r in await sql("select code from roles where scope = 'staff'")} - MONEY_ROLES
    assert {"support", "support_manager", "country_manager", "technical_admin"} <= roles
    for role in sorted(roles):
        p = await staff(role)
        for method, path in money:
            code = (await p.call(method, path, None if method in ("GET", "DELETE") else {})).status_code
            assert code in ((403,) if method == "GET" else (403, 404, 422)), f"{role} {method} {path}: {code}"
        page = await p.call("GET", f"/admin/organisations/{org}")
        assert page.status_code in (403, 404) or "plan" not in page.json(), role
        async with transaction() as db:  # the database itself gives them no money records either
            await db.become_user(p.id, True)
            for table in ("subscriptions", "invoices", "payments", "refunds", "billing_details", "billing_profiles"):
                assert await db.val(f"select count(*) from {table}") == 0, f"{role} {table}"  # noqa: S608

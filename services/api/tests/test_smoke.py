"""Every readable address answers sensibly for every kind of visitor, and nothing fails with a server error."""
import re
import uuid

import pytest

from app.main import app

from .conftest import organisation, sign_up, staff

GETS = [p for p, ops in app.openapi()["paths"].items() if "get" in ops]
WRITES = [(m.upper(), p) for p, ops in app.openapi()["paths"].items() for m in ops if m != "get"]
OPEN_WRITES = {"/api/v1/site/contact", "/api/v1/media/{mid}/played"}


async def test_every_get_answers(anon):
    owner = await sign_up()
    org = await organisation(owner)
    boss = await staff("super_admin")
    for who in (anon, owner, boss):
        for p in GETS:
            path = p.replace("{org}", org).replace("{kind}", "help").replace("{code}", "ZA").replace("{placement}", "home").replace("{slug}", "none").replace("{key}", "home.title")
            path = re.sub(r"\{\w+\}", str(uuid.uuid4()), path)
            q = {"name": "x", "org": org} if "similar" in p or p.endswith(("/matches", "/match", "/submitted")) else {"kind": "help"} if p == "/api/v1/content" else {}
            r = await who.call("GET", path, params=q)
            assert r.status_code < 500, f"{path} {r.status_code} {r.text}"
            if who is anon and r.status_code == 200:
                assert not re.search(r"/(me|admin|desk|research|organisations|conversations|people)\b", p.replace("/meta", "")) or p.endswith("/research/none"), f"{p} is open to visitors"


@pytest.mark.parametrize("method,path", WRITES)
async def test_writes_need_a_signed_in_person(method, path, anon):
    if path in OPEN_WRITES:
        return
    r = await anon.call(method, re.sub(r"\{\w+\}", str(uuid.uuid4()), path), {})
    assert r.status_code in (401, 403, 404, 422), f"{path} {r.status_code}"


async def test_customers_cannot_use_any_staff_address():
    who = await sign_up()
    await who.get("/me")
    for p in GETS:
        if re.search(r"/(admin|desk)/", p):
            r = await who.call("GET", re.sub(r"\{\w+\}", str(uuid.uuid4()), p.replace("{slug}", "terms")))
            assert r.status_code in (403, 404), f"{p} {r.status_code}"


async def test_health_and_headers(anon):
    r = await anon.call("GET", "/healthz")
    assert r.json() == {"ok": True} and r.headers["x-content-type-options"] == "nosniff" and r.headers["x-request-id"]
    assert (await anon.get("/readyz")) == {"ok": True}

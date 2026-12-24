"""Signing in: a stolen password, a device that was signed out, and a sign-in service that does not answer."""
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app import context
from app.config import settings
from app.context import Keys, decode_token
from app.errors import ApiError

from .conftest import Person, sign_up, sql


async def two_steps(p: Person) -> None:
    await sql("insert into auth.mfa_factors (id, user_id, factor_type, status, created_at, updated_at) values (gen_random_uuid(), %(u)s, 'totp', 'verified', now(), now()) returning id", u=p.id)


async def test_a_password_alone_opens_nothing_when_two_step_sign_in_is_on():
    p = await sign_up()
    await p.get("/me")
    await two_steps(p)
    for method, path, body in (("GET", "/me", None), ("GET", "/me/sessions", None), ("GET", "/me/notifications", None), ("POST", "/me/export", {}), ("POST", "/me/delete", {"when": "now"}), ("DELETE", f"/me/sessions/{p.session}", None)):
        r = await p.call(method, path, body)
        assert r.status_code == 403 and r.json()["error"]["code"] == "two_step_required", path
    seen = await p.get("/opportunities")  # public pages stay open, as for any visitor
    assert seen == await Person().get("/opportunities")
    p.aal = "aal2"
    assert (await p.get("/me"))["email"] == p.email


async def test_a_lost_phone_is_the_only_thing_a_password_can_still_report():
    p = await sign_up()
    await p.get("/me")
    await two_steps(p)
    p.aal = "aal2"
    code = (await p.post("/me/recovery-codes"))["codes"][0]
    p.aal = "aal1"
    assert (await p.call("POST", "/me/recover", {"code": "ABCD-EFGH-JKLM-NPQR"})).status_code == 422
    assert await sql("select 1 from audit_logs where actor_id = %(u)s and result = 'refused'", u=p.id)  # kept, although the request itself was undone
    await p.post("/me/recover", {"code": code})
    assert not await sql("select 1 from auth.mfa_factors where user_id = %(u)s", u=p.id)
    assert (await p.get("/me"))["email"] == p.email


async def test_a_device_that_was_signed_out_stops_at_once():
    """The token itself stays good for up to an hour, so its session is looked up each time."""
    p = await sign_up()
    await p.get("/me")
    await sql("delete from auth.sessions where id = %(s)s returning id", s=p.session)
    r = await p.call("GET", "/me")
    assert r.status_code == 401 and "signed out" in r.json()["error"]["message"]


async def test_the_session_of_somebody_else_does_not_help():
    a, b = await sign_up(), await sign_up()
    await a.get("/me")
    await b.get("/me")
    a.session = b.session
    assert (await a.call("GET", "/me")).status_code == 401


@pytest.mark.parametrize("without", ["exp", "sub", "session_id"])
async def test_a_token_must_say_who_until_when_and_on_which_device(without):
    p = await sign_up()
    claims = jwt.decode(p.token(), options={"verify_signature": False})
    del claims[without]
    token = jwt.encode(claims, settings().supabase_jwt_secret, algorithm="HS256")
    assert (await Person().call("GET", "/me", headers={"authorization": f"Bearer {token}"})).status_code == 401


class Service:
    """Stands in for the sign-in service."""
    def __init__(self, monkeypatch):
        self.private, self.asked, self.down = ec.generate_private_key(ec.SECP256R1()), 0, False
        self.keys = Keys()
        monkeypatch.setattr(context, "keys", self.keys)
        real = httpx.AsyncClient
        monkeypatch.setattr(context.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(self.answer)))

    def answer(self, _):
        self.asked += 1
        if self.down:
            return httpx.Response(503)
        jwk = jwt.algorithms.ECAlgorithm.to_jwk(self.private.public_key(), as_dict=True)
        return httpx.Response(200, json={"keys": [{**jwk, "kid": "one", "alg": "ES256"}]})

    def token(self, kid="one", key=None):
        return jwt.encode({"sub": "7d5c3c0e-6f6a-4c67-9a5e-0d3f0f2f0a11", "session_id": "7d5c3c0e-6f6a-4c67-9a5e-0d3f0f2f0a12", "aud": "authenticated", "iss": f"{settings().supabase_url}/auth/v1", "exp": time.time() + 60}, key or self.private, algorithm="ES256", headers={"kid": kid})


async def test_invented_key_names_cannot_flood_the_sign_in_service(monkeypatch):
    s = Service(monkeypatch)
    assert (await decode_token(s.token()))["sub"]
    for n in range(20):
        with pytest.raises(ApiError) as e:
            await decode_token(s.token(kid=f"made-up-{n}"))
        assert e.value.status == 401
    assert s.asked == 1
    with pytest.raises(ApiError):  # the right name with the wrong key
        await decode_token(s.token(key=ec.generate_private_key(ec.SECP256R1())))


async def test_members_stay_signed_in_while_the_sign_in_service_is_down(monkeypatch):
    s = Service(monkeypatch)
    await decode_token(s.token())
    s.down, s.keys.fetched, s.keys.tried = True, float("-inf"), float("-inf")
    assert (await decode_token(s.token()))["sub"] and s.asked == 2
    s.keys.known = {}
    with pytest.raises(ApiError) as e:  # nothing to check with is not the same as a bad sign-in, so nobody is signed out
        await decode_token(s.token())
    assert e.value.status == 503

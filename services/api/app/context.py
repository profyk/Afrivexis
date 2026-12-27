"""Who is asking, and what they may do. Every router receives a Ctx."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, Request

from . import ratelimit
from .config import settings
from .db import Db, transaction
from .errors import ApiError, forbidden, not_found

log = logging.getLogger("afrivexis.context")



class Keys:
    """The public keys that sign-in tokens are checked with. Kept for ten minutes, and fetched without holding up other people."""

    def __init__(self) -> None:
        self.known: dict[str, Any] = {}
        self.fetched = self.tried = float("-inf")
        self.lock = asyncio.Lock()

    async def find(self, kid: str) -> Any:
        old = lambda: time.monotonic() - self.fetched > 600  # noqa: E731
        if kid not in self.known or old():
            async with self.lock:
                # Anyone can invent a key name, so an unknown one makes us ask at most once every ten seconds.
                if (kid not in self.known or old()) and time.monotonic() - self.tried > 10:
                    self.tried = time.monotonic()
                    try:
                        await self.fetch()
                    except (httpx.HTTPError, ValueError, KeyError, TypeError, jwt.PyJWTError):
                        log.warning("the sign-in service does not give its keys")
        if kid in self.known:  # also while the sign-in service is down, because its keys rarely change
            return self.known[kid]
        if old():
            raise ApiError(503, "sign_in_unavailable", "We can’t check your sign-in right now. Please try again in a moment.")
        raise jwt.InvalidTokenError("unknown key")

    async def fetch(self) -> None:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{settings().supabase_url}/auth/v1/.well-known/jwks.json", headers={"apikey": settings().supabase_secret_key} if settings().supabase_secret_key else {})
        r.raise_for_status()
        self.known = {k["kid"]: jwt.PyJWK.from_dict(k).key for k in r.json()["keys"] if k.get("alg") in ("ES256", "RS256")}
        self.fetched = time.monotonic()


keys = Keys()


async def decode_token(token: str) -> dict[str, Any]:
    """Checks a Supabase access token: signature, expiry, issuer and audience."""
    s = settings()
    try:
        head = jwt.get_unverified_header(token)
        alg = head.get("alg")
        if alg == "HS256":
            if not s.supabase_jwt_secret:
                raise jwt.InvalidTokenError("shared-secret tokens are not accepted")
            key: Any = s.supabase_jwt_secret
        elif alg in ("ES256", "RS256"):
            key = await keys.find(str(head.get("kid")))
        else:
            raise jwt.InvalidTokenError("unexpected algorithm")
        claims = jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=f"{s.supabase_url}/auth/v1", options={"require": ["exp", "sub", "session_id"]})
        UUID(claims["sub"]), UUID(claims["session_id"])
        return claims
    except (jwt.PyJWTError, ValueError, TypeError) as e:
        raise ApiError(401, "sign_in_required", "Please sign in again.") from e


class Ctx:
    def __init__(self, db: Db, request: Request, claims: dict[str, Any] | None, user: dict[str, Any] | None, gate: dict[str, Any] | None = None):
        # Someone who turned on two-step sign-in and gave only the password is still a visitor. Otherwise a stolen password would be enough.
        half = bool(user and user["has_second_step"] and (claims or {}).get("aal") != "aal2")
        self.half_signed_in = (user, claims) if half else None
        if half:
            claims = user = None
        self.db, self.request, self.claims, self.maybe_user = db, request, claims, user
        self.request_id: str = request.state.request_id
        self.role_checked = False  # turns true once this request confirmed that the person's role opens what they ask for
        works = bool(user and user["account_kind"] == "staff" and user["status"] == "active")
        # A locked account, a day-old sign-in or a missing second step closes every staff tool, whatever the roles say.
        self.staff_locked = works and bool(gate and gate["locked"])
        self.two_step = not settings().require_staff_mfa or (claims or {}).get("aal") == "aal2"
        self.staff_expired = works and self.two_step and time.time() - self.signed_in_at > (gate or {}).get("hours", 12) * 3600
        self.staff = works and self.two_step and not self.staff_locked and not self.staff_expired

    @property
    def signed_in_at(self) -> float:
        return max((a.get("timestamp", 0) for a in (self.claims or {}).get("amr", []) if isinstance(a, dict)), default=0)

    @property
    def user(self) -> dict[str, Any]:
        if self.half_signed_in:
            raise ApiError(403, "two_step_required", "Enter the code from your authenticator app to finish signing in.")
        if not self.maybe_user:
            if self.claims:  # signed in, but without a profile yet: a first visit with Google or Apple, or an account our team made
                raise ApiError(403, "finish_sign_up", "Please finish signing up.")
            raise ApiError(401, "sign_in_required", "Please sign in.")
        return self.maybe_user

    @property
    def uid(self) -> UUID:
        return self.user["id"]

    async def can(self, org: UUID, perm: str) -> bool:
        return bool(await self.db.val("select app.can(%(o)s, %(p)s)", o=org, p=perm))

    async def require(self, org: UUID | None, perm: str) -> None:
        """Outsiders get "not found"; members without the right role get "not allowed"."""
        if org is None or not await self.can(org, perm):
            if org is not None and await self.db.val("select app.is_member(%(o)s)", o=org):
                raise forbidden()
            raise not_found("This organisation")

    async def staff_can(self, perm: str) -> bool:
        good = self.staff and bool(await self.db.val("select app.staff_can(%(p)s)", p=perm))
        self.role_checked = self.role_checked or good
        return good

    async def staff_countries(self, perm: str) -> list[str] | None:
        """The countries this person may work on. None means all of them."""
        return await self.db.val("select app.staff_countries(%(p)s)", p=perm)

    async def require_staff(self, *perms: str) -> None:
        for p in perms:
            if await self.staff_can(p):
                return
        if self.maybe_user and self.maybe_user["account_kind"] == "staff":
            if self.staff_locked:
                raise ApiError(403, "staff_locked", "Your access to the admin panel is locked. Please speak to the owner of Afrivexis.")
            if self.staff_expired:
                raise ApiError(403, "confirm_sign_in", "Your work session is over. Please confirm it’s you to go on.")
            if not self.staff:
                raise ApiError(403, "two_step_required", "Complete two-step sign-in to use staff tools.")
            self.refused("staff.refused", changes={"needed": list(perms)})
            raise forbidden()
        raise not_found("This page")

    def require_recent_sign_in(self) -> None:
        if self.user and time.time() - self.signed_in_at > settings().reauth_minutes * 60:
            raise ApiError(403, "confirm_sign_in", "For your safety, please confirm your password or code again.")

    async def audit(
        self, action: str, *, org: UUID | None = None, target: tuple[str, Any] | None = None, changes: dict[str, Any] | None = None, reason: str | None = None
    ) -> None:
        await write_audit(self.db, self.user, org, action, target=target, changes=changes, reason=reason, request_id=self.request_id)

    def refused(self, action: str, **more: Any) -> None:
        """Records a refusal. The error that follows undoes everything else of this request, so this is written after that, by itself."""
        self.db.after_error.append(lambda db: write_audit(db, self.maybe_user, None, action, request_id=self.request_id, result="refused", **more))

    async def limit(self, name: str, count: int, seconds: int) -> None:
        who = str(self.maybe_user["id"]) if self.maybe_user else client_ip(self.request)
        await ratelimit.hit(name, who, count, seconds)

    async def on(self, key: str) -> bool:
        """On for everyone, or in staff preview for signed-in staff."""
        f = await self.db.one("select enabled, staff_preview from feature_flags where key = %(k)s", k=key)
        return bool(f and (f["enabled"] or (f["staff_preview"] and self.staff)))

    async def feature(self, key: str) -> None:
        if not await self.on(key):
            raise ApiError(404, "not_available", "This feature is not switched on yet.")


async def write_audit(
    db: Db,
    user: dict[str, Any] | None,
    org: UUID | None,
    action: str,
    *,
    target: tuple[str, Any] | None = None,
    changes: dict[str, Any] | None = None,
    reason: str | None = None,
    request_id: str | None = None,
    result: str = "ok",
) -> None:
    kind = "system" if not user else user["account_kind"]
    await db.run(
        """insert into app.audit_logs (actor_id, actor_kind, organisation_id, action, target_type, target_id, changes, reason, result, request_id)
           values (%(a)s, %(k)s, %(o)s, %(act)s, %(tt)s, %(ti)s, %(c)s::text::jsonb, %(r)s, %(res)s, %(rid)s)""",
        a=user["id"] if user else None,
        k=kind,
        o=org,
        act=action,
        tt=target[0] if target else None,
        ti=str(target[1]) if target else None,
        c=json.dumps(changes, default=str) if changes else None,
        r=reason,
        res=result,
        rid=request_id,
    )


def client_ip(request: Request) -> str:
    if settings().trust_proxy and (fwd := request.headers.get("x-forwarded-for")):
        return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


USER_SQL = """select u.*, a.email as auth_email, a.email_confirmed_at, exists (select 1 from auth.mfa_factors f where f.user_id = a.id and f.status = 'verified') as has_second_step,
    exists (select 1 from auth.sessions s where s.id = %(session)s and s.user_id = a.id and (s.not_after is null or s.not_after > now())) as session_open
    from auth.users a left join app.users u on u.id = a.id where a.id = %(id)s"""


async def create_account(db: Db, uid: UUID, email: str, name: str, country: str | None, marketing: bool, versions: dict[str, str]) -> None:
    await db.run(
        "insert into users (id, email, display_name, adult_confirmed_at) values (%(i)s, %(e)s, %(n)s, now()) on conflict (id) do nothing", i=uid, e=email, n=name[:120]
    )
    await db.run(
        "insert into user_profiles (user_id, country_code) values (%(i)s, (select code from country_config where code = %(c)s)) on conflict do nothing", i=uid, c=country
    )
    for doc, version, granted in [("adult", "18+", True), ("terms", versions["terms"], True), ("privacy", versions["privacy"], True), ("marketing", "1", marketing)]:
        await db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, %(d)s, %(v)s, %(g)s)", u=uid, d=doc, v=version, g=granted)
    await write_audit(db, {"id": uid, "account_kind": "customer"}, None, "account.registered", target=("user", uid))


async def _load_user(db: Db, claims: dict[str, Any]) -> dict[str, Any] | None:
    uid, session = UUID(claims["sub"]), UUID(claims["session_id"])
    row = await db.one(USER_SQL, id=uid, session=session)
    if not row or not row["session_open"]:  # signed out from another device, or by our team: the token itself would live on for up to an hour
        raise ApiError(401, "sign_in_required", "You were signed out. Please sign in again.")
    if not row["email_confirmed_at"]:
        raise ApiError(403, "email_not_confirmed", "Please confirm your email address first.")
    if row["id"] is None:
        # First visit after confirming the email. The sign-up form stored these answers.
        meta = await db.val("select raw_user_meta_data from auth.users where id = %(i)s", i=uid) or {}
        versions = await db.val("select value from system_settings where key = 'legal_versions'")
        if meta.get("adult") is True and meta.get("accepted_terms") == versions["terms"] and str(meta.get("display_name", "")).strip():
            await create_account(db, uid, row["auth_email"], str(meta["display_name"]).strip(), meta.get("country"), meta.get("marketing") is True, versions)
            row = await db.one(USER_SQL, id=uid, session=session)
        else:
            return None
    assert row
    if row["status"] == "deleted":
        raise ApiError(401, "sign_in_required", "This account has been deleted.")
    if row["email"] != row["auth_email"]:
        await db.run("update users set email = %(e)s where id = %(i)s", e=row["auth_email"], i=uid)
        await write_audit(db, row, None, "account.email_changed", target=("user", uid))
        row["email"] = row["auth_email"]
    if not row["last_seen_at"] or time.time() - row["last_seen_at"].timestamp() > 600:
        await db.run("update users set last_seen_at = now() where id = %(i)s", i=uid)
    return row


STAFF_PATHS = ("/api/v1/admin/", "/api/v1/desk/", "/api/v1/research/")


async def _context(request: Request) -> AsyncIterator[Ctx]:
    header = request.headers.get("authorization", "")
    claims = await decode_token(header[7:]) if header.lower().startswith("bearer ") else None
    async with transaction() as db:
        user = await _load_user(db, claims) if claims else None
        gate = await db.one("""select coalesce((select locked_at is not null or status = 'left' from staff_profiles where user_id = %(u)s), false) as locked,
            coalesce((select (value ->> 'session_hours')::int from system_settings where key = 'staff_security'), 12) as hours""", u=user["id"]) if user and user["account_kind"] == "staff" else None
        ctx = Ctx(db, request, claims, user, gate)
        await db.become_user(str(ctx.maybe_user["id"]) if ctx.maybe_user else None, ctx.staff)
        yield ctx
        # The last lock on the staff tools: a tool that forgot to ask for a permission gives nothing back and saves nothing.
        if request.url.path.startswith(STAFF_PATHS) and not ctx.role_checked:
            log.error("a staff tool did not check the role: %s %s", request.method, request.url.path)
            raise forbidden()


# scope="function" commits before the response is sent, so a failed commit is never reported as success.
_Any = Annotated[Ctx, Depends(_context, scope="function")]


async def _before_the_code(ctx: _Any) -> Ctx:
    """Only for the way back in after losing the phone: the password was right, and the code can't be given."""
    if ctx.half_signed_in:
        (ctx.maybe_user, ctx.claims), ctx.half_signed_in = ctx.half_signed_in, None
        await ctx.db.become_user(str(ctx.uid), False)
    return ctx


# What an admin account may change: the staff tools, and its own sign-in and settings. Everything else belongs to customers, so a new page is closed to admins until it is added here.
_ADMIN_MAY = re.compile(r"/api/v1/((admin|desk|research|staff-invitations|support)/|me$|me/(?!plan/|whatsapp|results|invoice-details|calendar)"
                        r"|impact/observations|investment/checks/|results/[^/]+/check$|events$|events/[^/]+/(status|attendance)$)")
ADMIN_ONLY = "This is an admin account. It is only for running Afrivexis. Use a separate account, with another email address, as a customer, business or investor."


async def _signed_in(ctx: _Any) -> Ctx:
    if ctx.claims and not ctx.maybe_user:
        raise ApiError(403, "finish_sign_up", "Please finish signing up.")
    if ctx.user["status"] != "active":
        raise ApiError(403, "account_suspended", "Your account is suspended. You can read the reason and appeal from your account page.")
    if ctx.user["account_kind"] == "staff" and ctx.request.method not in ("GET", "HEAD") and not _ADMIN_MAY.match(ctx.request.url.path):
        raise ApiError(403, "admin_account_only", ADMIN_ONLY)
    return ctx


Public = _Any
BeforeTheCode = Annotated[Ctx, Depends(_before_the_code, scope="function")]
User = Annotated[Ctx, Depends(_signed_in, scope="function")]


def new_request_id() -> str:
    return uuid.uuid4().hex[:16]

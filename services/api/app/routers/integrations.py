"""API keys and webhooks for organisations, the partner API, inbound provider events and billing."""
import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request

from .. import mux, payments, paystack, ratelimit
from ..config import Settings, settings
from ..context import Ctx, Public, User
from ..db import transaction
from ..errors import ApiError, conflict, invalid, not_found
from ..jobs import safe_address
from ..notify import notify_org
from ..search import OppFilters, find
from .common import In, Page, Short, Size, Url, entitlement

router = APIRouter(tags=["integrations"])
partner = APIRouter(prefix="/partner/v1", tags=["partner API"])
inbound = APIRouter(prefix="/webhooks", include_in_schema=False)


def CONNECTIONS(s: Settings) -> list[tuple[str, str, bool, str]]:  # noqa: N802
    return [("Supabase", "Sign-in, database and private files", bool(s.supabase_url and s.supabase_secret_key), "SUPABASE_URL, SUPABASE_SECRET_KEY"), ("Resend", "Sending email", bool(s.resend_api_key), "RESEND_API_KEY"),
            ("Resend events", "Learning about bounced email", bool(s.resend_webhook_secret), "RESEND_WEBHOOK_SECRET"), ("ClamAV", "Checking uploads for viruses", bool(s.clamav_host), "CLAMAV_HOST"),
            ("Paystack", "Taking online payments", s.payments_ready, "PAYSTACK_SECRET_KEY, PAYSTACK_WEBHOOK_SECRET"),
            ("Mux", "Storing and playing uploaded videos", s.videos_enabled, "MUX_TOKEN_ID, MUX_TOKEN_SECRET, MUX_WEBHOOK_SECRET"),
            ("Expo", "Notifications on phones", s.push_ready, "EXPO_ACCESS_TOKEN"),
            ("Anthropic", "Written answers from the research assistant", bool(s.anthropic_api_key), "ANTHROPIC_API_KEY"), ("Sentry", "Error reports", bool(s.sentry_dsn), "SENTRY_DSN"), ("Redis", "Shared request limits when several servers run", bool(s.redis_url), "REDIS_URL")]


async def _allowed(ctx: Ctx, org: UUID) -> None:
    await ctx.feature("partner_api")
    await ctx.require(org, "api.manage")
    if not await entitlement(ctx.db, "api_access", org=org):
        raise ApiError(402, "plan_limit", "API access comes with the Corporate and Institution plans.")


class KeyIn(In):
    name: Short
    scopes: list[Literal["opportunities:read", "companies:read", "notices:write"]]
    days: Annotated[int, Query(ge=1, le=365)] = 365


@router.get("/organisations/{org}/integrations")
async def integrations(org: UUID, ctx: User):
    await ctx.require(org, "api.manage")
    return {"available": bool(await entitlement(ctx.db, "api_access", org=org)), "official": bool(await ctx.db.val("select app.official_publisher(%(o)s)", o=org)), "keys": await ctx.db.all("select id, name, prefix, scopes, last_used_at, expires_at, revoked_at, created_at from api_keys where organisation_id = %(o)s order by created_at desc", o=org),
            "webhooks": await ctx.db.all("select w.id, w.url, w.events, w.active, w.failures, w.created_at, (select json_agg(x) from (select event, status, response_code, last_error, created_at from webhook_deliveries d where d.endpoint_id = w.id order by created_at desc limit 10) x) as recent from webhook_endpoints w where w.organisation_id = %(o)s", o=org)}


@router.post("/organisations/{org}/api-keys", status_code=201)
async def add_key(org: UUID, body: KeyIn, ctx: User):
    official = await ctx.db.val("select app.official_publisher(%(o)s)", o=org)
    if "notices:write" in body.scopes and not official:
        raise conflict("not_official", "Only a confirmed official body can post notices with a key.")
    if body.scopes == ["notices:write"]:
        await ctx.feature("partner_api")
        await ctx.require(org, "api.manage")
    else:
        await _allowed(ctx, org)
    ctx.require_recent_sign_in()
    if not body.scopes or not 1 <= body.days <= 365:
        raise invalid("scopes", "Choose what the key may do, for up to a year.")
    key = "afx_" + secrets.token_urlsafe(32)
    async with ctx.db.system() as db:
        if await db.val("select count(*) from api_keys where organisation_id = %(o)s and revoked_at is null and expires_at > now()", o=org) >= 10:
            raise conflict("too_many", "You can have up to 10 working keys.")
        row = await db.insert("api_keys", organisation_id=org, name=body.name, prefix=key[:10], key_hash=hashlib.sha256(key.encode()).hexdigest(), scopes=list(set(body.scopes)), created_by=ctx.uid, expires_at=datetime.now(UTC) + timedelta(days=body.days))
    await ctx.audit("api_key.created", org=org, target=("api_key", row["id"]), changes={"name": body.name, "scopes": body.scopes})
    return {**row, "key": key, "note": "Copy this key now. It is not shown again."}


@router.delete("/organisations/{org}/api-keys/{kid}")
async def revoke_key(org: UUID, kid: UUID, ctx: User):
    await ctx.require(org, "api.manage")
    async with ctx.db.system() as db:
        if not await db.run("update api_keys set revoked_at = now() where id = %(k)s and organisation_id = %(o)s and revoked_at is null", k=kid, o=org):
            raise not_found("This key")
    await ctx.audit("api_key.revoked", org=org, target=("api_key", kid))
    return {"ok": True}


class HookIn(In):
    url: Url
    events: list[Literal["opportunity.published", "opportunity.changed", "rfq.invited", "quotation.received"]]


@router.post("/organisations/{org}/webhooks", status_code=201)
async def add_hook(org: UUID, body: HookIn, ctx: User):
    await _allowed(ctx, org)
    try:
        async with ctx.db.away():
            await asyncio.to_thread(safe_address, body.url)
    except (ValueError, OSError) as e:
        raise invalid("url", "Use a public https address that is already online.") from e
    if not body.events:
        raise invalid("events", "Choose at least one event.")
    secret = "whsec_" + secrets.token_urlsafe(32)
    async with ctx.db.system() as db:
        if await db.val("select count(*) from webhook_endpoints where organisation_id = %(o)s", o=org) >= 5:
            raise conflict("too_many", "You can have up to 5 webhook addresses.")
        row = await db.insert("webhook_endpoints", organisation_id=org, url=body.url, secret=secret, events=list(set(body.events)), created_by=ctx.uid)
    await ctx.audit("webhook.created", org=org, target=("webhook", row["id"]), changes={"url": body.url})
    return {**row, "secret": secret, "note": "Copy this signing secret now. It is not shown again."}


@router.delete("/organisations/{org}/webhooks/{wid}")
async def drop_hook(org: UUID, wid: UUID, ctx: User):
    await ctx.require(org, "api.manage")
    async with ctx.db.system() as db:
        if not await db.run("delete from webhook_endpoints where id = %(w)s and organisation_id = %(o)s", w=wid, o=org):
            raise not_found("This webhook")
    await ctx.audit("webhook.deleted", org=org, target=("webhook", wid))
    return {"ok": True}


# ---------- The plan of an organisation. Buying and stopping it is in routers/payments.py ----------
@router.get("/organisations/{org}/billing")
async def billing(org: UUID, ctx: User):
    await ctx.require(org, "billing.read")
    sub = await ctx.db.one("select plan_code, starts_at, ends_at, origin from subscriptions where organisation_id = %(o)s and status = 'active' and (ends_at is null or ends_at > now())", o=org)
    code = sub["plan_code"] if sub else "business_free"
    async with ctx.db.system() as db:
        used = await db.one("select (select count(*) from organisation_members where organisation_id = %(o)s and status = 'active') as members, (select count(*) from bids where organisation_id = %(o)s and stage in ('deciding','preparing','ready')) as open_bids, (select count(*) from media where organisation_id = %(o)s and provider = 'mux') as videos, (select count(*) from media where organisation_id = %(o)s and provider in ('youtube','vimeo') and project_id is null) as links", o=org)
    return {"plan": await ctx.db.one("select * from subscription_plans where code = %(c)s", c=code), "subscription": sub, "limits": await ctx.db.all("select key, value, label from plan_entitlements where plan_code = %(c)s and (key <> 'video_uploads' or %(v)s) order by label", c=code, v=settings().videos_enabled), "used": used,
            "payments_open": bool(await ctx.db.val("select enabled from feature_flags where key = 'billing'")), "pay": await payments.state(ctx.db, org, None)}


# ---------- Partner API ----------
async def api_key(ctx: Ctx, authorization: str | None, scope: str) -> dict[str, Any]:
    token = (authorization or "").removeprefix("Bearer ").strip()
    async with ctx.db.system() as db:
        k = await db.one("select k.id, k.organisation_id, k.scopes from api_keys k join organisations o on o.id = k.organisation_id and o.status = 'active' where k.key_hash = %(h)s and k.revoked_at is null and k.expires_at > now()", h=hashlib.sha256(token.encode()).hexdigest()) if token.startswith("afx_") else None
        if not k:
            raise ApiError(401, "bad_key", "This API key is missing, wrong or no longer valid.")
        if scope not in k["scopes"]:
            raise ApiError(403, "scope_missing", f"This key does not have the {scope} scope.")
        await ratelimit.hit("partner", str(k["id"]), 120, 60)
        # An official body posts its own notices free of charge. Reading in bulk needs a plan.
        if scope != "notices:write" and not await entitlement(db, "api_access", org=k["organisation_id"]):
            raise ApiError(402, "plan_limit", "API access is not part of this organisation’s plan.")
        await db.run("update api_keys set last_used_at = now() where id = %(k)s", k=k["id"])
    return k


@partner.get("/opportunities")
async def partner_opps(ctx: Public, f: Annotated[OppFilters, Query()], page: Page = 1, size: Size = 50, x_api_key: Annotated[str | None, Header()] = None):
    """Public finds only, always with the source and its credit line."""
    await api_key(ctx, x_api_key, "opportunities:read")
    data = await find(ctx.db, f, page, size)
    data["credits"] = [r["attribution"] for r in await ctx.db.all("select distinct attribution from data_sources where name = any(%(n)s) and attribution is not null", n=list({r["source_name"] for r in data["items"]}))]
    return data


@partner.get("/companies")
async def partner_companies(ctx: Public, country: str | None = None, page: Page = 1, size: Size = 50, x_api_key: Annotated[str | None, Header()] = None):
    await api_key(ctx, x_api_key, "companies:read")
    return await ctx.db.page("select *, count(*) over() as total_ from public_companies where (%(c)s::text is null or country_code = %(c)s) order by name", page, size, c=country)


# ---------- Events from Resend ----------
def check_svix(secret: str, headers: Any, body: bytes) -> str:
    """Resend signs its events the Svix way: HMAC-SHA256 over id.timestamp.body."""
    mid, stamp, sigs = headers.get("svix-id"), headers.get("svix-timestamp"), headers.get("svix-signature", "")
    try:
        if not mid or abs(time.time() - int(stamp)) > 300:
            raise ValueError
        key = base64.b64decode(secret.removeprefix("whsec_"))
    except (ValueError, TypeError, binascii.Error) as e:
        raise ApiError(401, "bad_signature", "The signature is not valid.") from e
    want = base64.b64encode(hmac.new(key, f"{mid}.{stamp}.".encode() + body, hashlib.sha256).digest()).decode()
    if not any(hmac.compare_digest(want, s.split(",", 1)[1]) for s in sigs.split() if s.startswith("v1,")):
        raise ApiError(401, "bad_signature", "The signature is not valid.")
    return mid


@inbound.post("/mux")
async def mux_events(request: Request) -> dict[str, Any]:
    """Mux says when an uploaded video is ready or could not be read. Events about videos we do not know are left alone."""
    if not settings().videos_enabled:
        raise not_found("This page")
    raw = await request.body()
    mux.check(request.headers, raw)
    event: dict[str, Any] = json.loads(raw)
    kind, data = str(event.get("type")), event.get("data") or {}
    async with transaction() as db:
        if not await db.run("insert into webhook_events (provider, event_id, kind) values ('mux', %(i)s, %(k)s) on conflict do nothing", i=str(event.get("id")), k=kind):
            return {"ok": True, "repeat": True}
        if kind not in ("video.asset.ready", "video.asset.errored", "video.upload.errored"):
            return {"ok": True}
        m = await db.one("select id, organisation_id, about from media where status = 'processing' and (upload_id in (%(u)s, %(d)s) or id::text = %(p)s) for update", u=data.get("upload_id"), d=data.get("id"), p=data.get("passthrough"))
        if not m:
            return {"ok": True}
        play = next((p["id"] for p in data.get("playback_ids") or [] if p.get("policy") == "public"), None)
        seconds, most = round(data.get("duration") or 0), settings().mux_max_minutes
        if kind == "video.asset.ready" and play and seconds <= most * 60:
            await db.run("update media set status = 'waiting', video_id = %(p)s, asset_id = %(a)s, seconds = %(s)s where id = %(i)s", p=play, a=data["id"], s=seconds, i=m["id"])
            title, body = "Your video is ready", f"{m['about']}. Our team looks at it before other people can see it."
        else:
            await db.run("delete from media where id = %(i)s", i=m["id"])
            title, body = "Your video was not saved", f"{m['about']}. " + (f"Videos can be up to {most} minutes long." if seconds > most * 60 else "The file could not be read. Try again with an MP4 file.")
        await notify_org(db, m["organisation_id"], "company.edit", "work", title, body, "/portal/posts")
    return {"ok": True}


@inbound.post("/paystack")
async def paystack_events(request: Request) -> dict[str, Any]:
    """Paystack says that something happened. We never take its word for the amount: we ask Paystack ourselves. Doing that twice changes nothing, so repeated messages are harmless."""
    if not settings().payments_ready:
        raise not_found("This page")
    raw = await request.body()
    paystack.check(request.headers, raw)
    event: dict[str, Any] = json.loads(raw)
    kind, data = str(event.get("event")), event.get("data") or {}
    try:
        if kind == "charge.success":
            await payments.look(str(data.get("reference")))
        elif kind.startswith("refund."):
            await payments.look_refunds(str(data.get("transaction_reference")), data.get("refund_reference"))
        elif kind.startswith("charge.dispute."):
            await payments.disputed(kind, data)
    except paystack.Unsure as e:
        raise ApiError(503, "try_again", "Please send this again later.") from e
    return {"ok": True}


@inbound.post("/resend")
async def resend(request: Request) -> dict[str, Any]:
    if not settings().resend_webhook_secret:
        raise not_found("This page")
    raw = await request.body()
    mid = check_svix(settings().resend_webhook_secret, request.headers, raw)
    event: dict[str, Any] = json.loads(raw)
    async with transaction() as db:
        if not await db.run("insert into webhook_events (provider, event_id, kind) values ('resend', %(i)s, %(k)s) on conflict do nothing", i=mid, k=event.get("type")):
            return {"ok": True, "repeat": True}
        data = event.get("data", {})
        permanent = event.get("type") == "email.complained" or (event.get("type") == "email.bounced" and str((data.get("bounce") or {}).get("type", "Permanent")).lower() == "permanent")
        if permanent:
            for to in data.get("to", []):
                await db.run("insert into email_suppressions (email, reason) values (lower(%(e)s), %(r)s) on conflict do nothing", e=to, r=event["type"])
        if event.get("type") in ("email.delivered", "email.bounced", "email.complained", "email.delivery_delayed", "email.failed"):
            await db.run("update email_outbox set events = events || to_jsonb(%(t)s::text) where provider_id = %(p)s", t=event["type"], p=data.get("email_id"))
        if event.get("type") == "email.failed":
            await db.run("update email_outbox set status = 'failed', last_error = 'Provider reported a failure' where provider_id = %(p)s", p=data.get("email_id"))
    return {"ok": True}

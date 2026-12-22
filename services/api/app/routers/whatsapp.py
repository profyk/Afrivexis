"""Linking a WhatsApp number, and the events Meta sends us."""
import hmac
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Request, Response

from ..config import settings
from ..context import User
from ..errors import ApiError, conflict, not_found
from ..whatsapp import check_signature, code_hash, receive

router = APIRouter(prefix="/me/whatsapp", tags=["whatsapp"])
inbound = APIRouter(prefix="/webhooks", include_in_schema=False)
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no look-alikes


@router.get("")
async def status(ctx: User):
    on = await ctx.on("whatsapp") and settings().whatsapp_ready
    r = await ctx.db.one("select phone, linked_at, paused_at, code_expires_at from whatsapp_links where user_id = %(u)s", u=ctx.uid)
    return {"available": on, "linked": bool(r and r["linked_at"]), "paused": bool(r and r["paused_at"]), "phone": f"…{r['phone'][-4:]}" if r and r["phone"] else None, "waiting": bool(r and not r["linked_at"] and r["code_expires_at"])}


@router.post("/link", status_code=201)
async def link(ctx: User):
    await ctx.feature("whatsapp")
    if not settings().whatsapp_ready:
        raise conflict("not_set_up", "WhatsApp alerts are not set up yet.")
    await ctx.limit("whatsapp_link", 5, 3600)
    code = "".join(secrets.choice(LETTERS) for _ in range(8))
    async with ctx.db.system() as db:
        await db.run("""insert into whatsapp_links (user_id, code_hash, code_expires_at) values (%(u)s, %(h)s, now() + interval '15 minutes')
            on conflict (user_id) do update set code_hash = excluded.code_hash, code_expires_at = excluded.code_expires_at""", u=ctx.uid, h=code_hash(code))
    return {"url": f"https://wa.me/{settings().whatsapp_number}?text={quote(f'JOIN {code}')}", "message": f"JOIN {code}", "expires_in_minutes": 15}


@router.delete("")
async def unlink(ctx: User):
    async with ctx.db.system() as db:
        await db.run("delete from whatsapp_links where user_id = %(u)s", u=ctx.uid)
        await db.run("delete from whatsapp_outbox where user_id = %(u)s and status = 'queued'", u=ctx.uid)
        await db.run("insert into user_consents (user_id, document, version, granted) values (%(u)s, 'whatsapp', '1', false)", u=ctx.uid)
    await ctx.audit("whatsapp.unlinked", target=("user", ctx.uid))
    return {"ok": True}


@inbound.get("/whatsapp")
async def confirm(request: Request):
    q, want = request.query_params, settings().whatsapp_verify_token
    if not want or q.get("hub.mode") != "subscribe" or not hmac.compare_digest(q.get("hub.verify_token", "").encode(), want.encode()):
        raise ApiError(403, "not_allowed", "The token is not right.")
    return Response(q.get("hub.challenge", ""), media_type="text/plain")


@inbound.post("/whatsapp")
async def events(request: Request):
    if not settings().whatsapp_app_secret:
        raise not_found("This page")
    raw = await request.body()
    check_signature(request.headers.get("x-hub-signature-256"), raw)
    await receive(raw)
    return {"ok": True}

"""Phones that get notifications. A phone belongs to the sign-in that registered it."""
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import Field

from ..config import settings
from ..context import User
from ..errors import conflict, not_found
from ..push import queue
from .common import In

router = APIRouter(prefix="/me/push", tags=["push"])
MOST = 10  # phones for one person


@router.get("")
async def phones(ctx: User):
    rows = await ctx.db.all("select id, name, platform, quiet, last_seen_at, session_id from push_devices where user_id = %(u)s order by last_seen_at desc", u=ctx.uid)
    here = str((ctx.claims or {}).get("session_id"))
    return {"available": await ctx.on("push") and settings().push_ready, "phones": [{**{k: v for k, v in r.items() if k != "session_id"}, "current": str(r["session_id"]) == here} for r in rows]}


class PhoneIn(In):
    token: str = Field(pattern=r"^Expo(nent)?PushToken\[[A-Za-z0-9_-]{10,100}\]$")
    platform: Literal["android", "ios"]
    name: str = Field("", max_length=80)
    time_zone: str = Field("Africa/Johannesburg", max_length=64)


@router.put("")
async def register(body: PhoneIn, ctx: User):
    """The app calls this when somebody switches notifications on, and each time it opens after that."""
    await ctx.feature("push")
    if not settings().push_ready:
        raise conflict("not_set_up", "Phone notifications are not set up yet.")
    await ctx.limit("push_register", 60, 3600)
    vals = body.model_dump() | {"user_id": ctx.uid, "session_id": (ctx.claims or {})["session_id"]}
    try:
        ZoneInfo(body.time_zone)
    except (KeyError, ValueError, OSError):  # a phone may use a name that we don't know
        vals["time_zone"] = "Africa/Johannesburg"
    async with ctx.db.system() as db:
        # Somebody else used this phone before. What waits for them must not reach the new person.
        await db.run("delete from push_devices where token = %(t)s and user_id <> %(u)s", t=body.token, u=ctx.uid)
        row = await db.one("""insert into push_devices (user_id, token, session_id, platform, name, time_zone) values (%(user_id)s, %(token)s, %(session_id)s, %(platform)s, %(name)s, %(time_zone)s)
            on conflict (token) do update set session_id = excluded.session_id, name = excluded.name, time_zone = excluded.time_zone, last_seen_at = now() returning id, quiet""", **vals)
        await db.run("delete from push_devices where user_id = %(u)s and id not in (select id from push_devices where user_id = %(u)s order by last_seen_at desc limit %(n)s)", u=ctx.uid, n=MOST)
    return row


class QuietIn(In):
    quiet: bool


@router.patch("/{pid}")
async def change(pid: UUID, body: QuietIn, ctx: User):
    async with ctx.db.system() as db:
        if not await db.run("update push_devices set quiet = %(q)s where id = %(i)s and user_id = %(u)s", q=body.quiet, i=pid, u=ctx.uid):
            raise not_found("This phone")
    return {"ok": True}


@router.delete("/{pid}")
async def remove(pid: UUID, ctx: User):
    async with ctx.db.system() as db:
        if not await db.run("delete from push_devices where id = %(i)s and user_id = %(u)s", i=pid, u=ctx.uid):
            raise not_found("This phone")
    return {"ok": True}


@router.post("/test", status_code=201)
async def test(ctx: User):
    """Sends one notification to every phone of this person, also at night."""
    await ctx.feature("push")
    await ctx.limit("push_test", 5, 3600)
    async with ctx.db.system() as db:
        await queue(db, ctx.uid, "account", "It works. This is a test from Afrivexis.", "/account/alerts", None)
    return {"ok": True}

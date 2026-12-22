"""Interface languages. Draft translations ship with the apps; staff corrections here go live without a release."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import Field

from ..context import Public, User
from ..errors import conflict, not_found
from .common import In, Reason

router = APIRouter(tags=["languages"])


@router.get("/languages")
async def languages(ctx: Public):
    if not await ctx.on("languages"):
        return await ctx.db.all("select code, name, english_name, status from ui_languages where code = 'en'")
    return await ctx.db.all("select code, name, english_name, status, checked_on from ui_languages where status <> 'off' order by sort")


@router.get("/languages/{code}")
async def strings(code: str, ctx: Public):
    lang = await ctx.db.one("select code, name, status from ui_languages where code = %(c)s and status <> 'off'", c=code)
    if not lang:
        raise not_found("This language")
    return {**lang, "strings": {r["key"]: r["value"] for r in await ctx.db.all("select key, value from ui_strings where language = %(c)s", c=code)}}


class StringsIn(In):
    strings: Annotated[dict[str, str | None], Field(max_length=500)]  # an empty value goes back to the wording in the app


@router.put("/desk/languages/{code}/strings")
async def save(code: str, body: StringsIn, ctx: User):
    await ctx.require_staff("site.edit")
    if not await ctx.db.val("select 1 from ui_languages where code = %(c)s", c=code):
        raise not_found("This language")
    for k, v in body.strings.items():
        if v and v.strip():
            await ctx.db.run("insert into ui_strings (language, key, value, updated_by) values (%(c)s, %(k)s, %(v)s, %(u)s) on conflict (language, key) do update set value = excluded.value, updated_by = excluded.updated_by, updated_at = now()", c=code, k=k[:200], v=v.strip(), u=ctx.uid)
        else:
            await ctx.db.run("delete from ui_strings where language = %(c)s and key = %(k)s", c=code, k=k[:200])
    await ctx.audit("language.edited", target=("language", code), changes={"keys": sorted(body.strings)[:50]})
    return {"ok": True}


class StatusIn(In):
    status: Literal["off", "draft", "checked"]
    note: Reason


@router.put("/desk/languages/{code}")
async def set_status(code: str, body: StatusIn, ctx: User):
    """"Checked" records who confirmed that a fluent speaker read it."""
    await ctx.require_staff("site.publish")
    if code == "en" and body.status != "checked":
        raise conflict("main_language", "English is the main language and stays on.")
    done = body.status == "checked"
    if not await ctx.db.update("ui_languages", {"code": code}, {"status": body.status, "check_note": body.note, "checked_by": ctx.uid if done else None, "checked_on": date.today() if done else None}, "code"):
        raise not_found("This language")
    await ctx.audit("language.status", target=("language", code), changes={"status": body.status}, reason=body.note)
    return {"ok": True}

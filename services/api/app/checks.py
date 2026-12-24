"""The free automatic check of pictures and videos. Nothing is sent to a checking service, and nothing goes live because of it.

It finds copies, pictures our team refused before, signs of a scam in the words, poor pictures and links that do not play.
A person still looks at everything, with these warnings beside it. It cannot see what a picture shows."""
from __future__ import annotations

import logging
from typing import Any

import httpx

from .batch import Faults
from .context import write_audit
from .db import Db, transaction
from .notify import notify_org
from .scam import signs

log = logging.getLogger("afrivexis.checks")
WARNINGS = {  # what staff read
    "refused_before": "Our team refused this one before.", "copy": "Another merchant already uses this one.", "scam_words": "The words around it have signs of a scam.",
    "often_refused": "We refused several items from this merchant in the last 30 days.", "caution": "This merchant has a caution.",
    "blank": "It is almost one plain colour.", "dark": "It is very dark.", "blurred": "It is blurred.", "not_checked": "The video’s own site did not answer, so the link was not checked.",
}
BROKEN = {"video_gone": "We cannot find this video. It may be private or deleted.", "video_closed": "This video cannot be played on other websites. Allow embedding in its settings, then try again."}
SITES = {"youtube": "https://www.youtube.com/oembed", "vimeo": "https://vimeo.com/api/oembed.json"}
TRIES = 5


def explain(codes: list[str]) -> list[dict[str, str]]:
    """Warnings in words, for our team."""
    return [{"code": c, "text": WARNINGS.get(c) or BROKEN.get(c, c)} for c in codes]


class TryLater(Exception):
    """The video's site did not answer. The check runs again later."""


async def ask_site(provider: str, key: str, seconds: float = 15) -> tuple[str | None, str]:
    """Why a linked video does not play, if so, and the words its site shows with it. No account or key is needed for this."""
    number, _, secret = key.partition("?h=")
    page = f"https://www.youtube.com/watch?v={key}" if provider == "youtube" else f"https://vimeo.com/{number}{'/' + secret if secret else ''}"
    try:
        async with httpx.AsyncClient(timeout=seconds) as c:
            r = await c.get(SITES[provider], params={"url": page, "format": "json"})
        if r.status_code in (400, 404):
            return "video_gone", ""
        if r.status_code == 401:
            return "video_closed", ""
        # Anything else, 403 too, may be about our server and not about the video, so it is never held against the merchant.
        r.raise_for_status()
        d = r.json()
        return None, f"{d.get('title') or ''}\n{d.get('description') or ''}"
    except (httpx.HTTPError, ValueError, AttributeError) as e:
        raise TryLater(f"{provider}: {type(e).__name__}") from e


async def warnings(db: Db, m: dict[str, Any], words: str = "") -> list[str]:
    """What our own records say about one item. `db` must run as the system."""
    out = []
    if m["look"] or m["video_id"]:
        same = "(bit_count(look # %(l)s::bit(64)) <= 4 or (provider = %(p)s and video_id = %(v)s))"
        q = {"l": m["look"], "p": m["provider"], "v": m["video_id"], "o": m["organisation_id"]}
        if await db.val(f"select 1 from refused_media where {same} limit 1", **q):  # noqa: S608
            out.append("refused_before")
        if await db.val(f"select 1 from media where organisation_id <> %(o)s and {same} limit 1", **q):  # noqa: S608
            out.append("copy")
    if signs(m["about"], words):
        out.append("scam_words")
    if await db.val("select caution_note from organisations where id = %(o)s", o=m["organisation_id"]):
        out.append("caution")
    if await db.val("select count(*) from refused_media where organisation_id = %(o)s and created_at > now() - interval '30 days'", o=m["organisation_id"]) >= 3:
        out.append("often_refused")
    return out


async def store(db: Db, m: dict[str, Any], words: str = "", more: list[str] | None = None) -> list[str]:
    found = [*await warnings(db, m, words), *(more or [])]
    await db.run("update media set check_status = %(s)s, warnings = %(w)s, checked_at = now() where id = %(m)s and status in ('waiting','processing')", s="warned" if found else "clear", w=found, m=m["id"])
    return found


async def remember(db: Db, m: dict[str, Any]) -> None:
    """Keeps how a refused picture looked, or which video it was."""
    await db.insert("refused_media", organisation_id=m["organisation_id"], look=m["look"], provider=m["provider"], video_id=m["video_id"])


# ---------- Background work ----------
TAKE = "select id, organisation_id, kind, about, provider, video_id, look::text as look, check_tries from media where "


async def broken(db: Db, m: dict[str, Any], why: str) -> None:
    if await db.run("update media set status = 'broken', check_status = 'warned', warnings = %(w)s, checked_at = now(), reviewed_by = null, reviewed_at = null where id = %(m)s and status in ('waiting','shown')", w=[why], m=m["id"]):
        await write_audit(db, None, m["organisation_id"], "media.broken", target=("media", m["id"]), changes={"why": why})
        await notify_org(db, m["organisation_id"], "company.edit", "work", f"This video does not play: {m['about']}", BROKEN[why], "/portal/posts")


async def due() -> int:
    """Checks what could not be checked when it was added, such as a link whose site did not answer."""
    async with transaction() as db:
        rows = await db.all(TAKE + "status = 'waiting' and check_status = 'due' and check_next <= now() order by check_next limit 50")
    faults = Faults()

    async def look(m: dict[str, Any]) -> None:
        why, words, more = None, "", []
        if m["provider"] in SITES:
            try:
                why, words = await ask_site(m["provider"], m["video_id"])
            except TryLater as e:
                log.info("video link not checked: %s", e)
                if m["check_tries"] + 1 < TRIES:
                    async with transaction() as db:
                        await db.run("update media set check_tries = check_tries + 1, check_next = now() + make_interval(mins => %(w)s) where id = %(m)s", w=5 * 2 ** m["check_tries"], m=m["id"])
                    return
                more = ["not_checked"]
        async with transaction() as db:
            if why:
                await broken(db, m, why)
            else:
                await store(db, m, words, more)
    done = await faults.guard("media", rows, look)
    faults.report()
    return done


async def links() -> int:
    """Once a week for each public video: does its link still play? One that does not is taken down, and the merchant is told."""
    async with transaction() as db:
        rows = await db.all(TAKE + "status = 'shown' and provider in ('youtube','vimeo') and coalesce(checked_at, created_at) < now() - interval '7 days' order by coalesce(checked_at, created_at) limit 100")
    down, faults = 0, Faults()

    async def look(m: dict[str, Any]) -> None:
        nonlocal down
        try:
            why, _ = await ask_site(m["provider"], m["video_id"])
        except TryLater:
            return
        async with transaction() as db:
            if why:
                await broken(db, m, why)
                down += 1
            else:
                await db.run("update media set checked_at = now() where id = %(m)s", m=m["id"])
    await faults.guard("video", rows, look)
    faults.report()
    return down

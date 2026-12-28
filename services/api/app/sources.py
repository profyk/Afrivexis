"""May we publish something from this address? The register of sources decides, and people keep the register."""
from __future__ import annotations

from typing import Any

from .db import Db
from .errors import conflict

# The source a web address belongs to. The most exact website wins.
OWNER_OF = "select w.source_id from source_sites w where {host} = w.host or right({host}, length(w.host) + 1) = '.' || w.host order by length(w.host) desc limit 1"


async def only_confirmed(db: Db) -> bool:
    return bool(await db.val("select (value->>'only_confirmed')::boolean from system_settings where key = 'source_rule'"))


async def must_be_open(db: Db, url: str | None = None, source_id: object = None, own: bool = False) -> None:
    """A refused source is always closed. When the rule is on, a source must also be confirmed, and not too long ago. `own` is what a member says about themselves."""
    if not url and not source_id:
        return
    where = "s.id = %(s)s" if source_id else f"s.id = ({OWNER_OF.format(host='app.url_host(%(l)s)')})"
    s = await db.one(f"select s.name, s.inside, s.state, s.state = 'confirmed' and s.confirm_again_on > current_date as good from data_sources s where {where}", s=source_id, l=url)  # noqa: S608
    if s and s["inside"]:
        return
    if s and s["state"] == "refused":
        raise conflict("source_refused", f"We refused {s['name']} as a source, so nothing is published from it.")
    if not own and not (s and s["good"]) and await only_confirmed(db):
        raise conflict("source_not_confirmed", "Nobody has confirmed this source yet, or it is time to confirm it again. Open Sources to do that.")


async def confirm_again(db: Db, by: object, s: dict[str, Any], why: str) -> None:
    """A confirmed source that changed waits for a new confirmation. Imports stop until then."""
    if s["state"] == "confirmed":
        await db.run("update data_sources set state = 'waiting', confirmed_at = null, confirmed_by = null, confirm_again_on = null, import_enabled = false where id = %(i)s", i=s["id"])
        await db.run("insert into source_checks (source_id, decision, note, checked_by) values (%(i)s, 'waiting', %(n)s, %(u)s)", i=s["id"], n=why, u=by)

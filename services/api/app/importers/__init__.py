"""Runs a source's importer: change detection, duplicate detection, provenance and a run log.

Imported records are never "verified active". The database refuses that status without a named
reviewer, and each source chooses between the review queue and a clearly labelled lead.
"""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from ..db import Db, transaction
from ..errors import conflict
from ..sources import must_be_open
from . import etenders

IMPORTERS = {"etenders_ocds": etenders.fetch}


def fingerprint(rec: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in rec.items() if k != "raw"}, sort_keys=True, default=str).encode()).hexdigest()


async def guess_sectors(db: Db, text: str) -> list[Any]:
    low = f" {text.lower()} "
    rows = await db.all("select id, keywords from sectors where status = 'active' and cardinality(keywords) > 0")
    ranked = sorted(((sum(k in low for k in r["keywords"]), r["id"]) for r in rows), key=lambda x: -x[0])
    return [i for n, i in ranked[:2] if n]


async def save_record(db: Db, source: dict[str, Any], run_id: Any, rec: dict[str, Any]) -> str:
    """Returns created, updated, unchanged or duplicate."""
    digest = fingerprint(rec)
    old = await db.one("select * from source_records where source_id = %(s)s and external_id = %(e)s for update", s=source["id"], e=rec["external_id"])
    if old and old["content_hash"] == digest and old["status"] != "failed":
        await db.run("update source_records set retrieved_at = now(), run_id = %(r)s where id = %(i)s", r=run_id, i=old["id"])
        return "unchanged"
    fields = {k: rec.get(k) for k in ("title", "description", "buyer_name", "country_code", "location", "procurement_class", "published_on", "closes_at", "value_min", "value_max", "currency", "submission_method", "source_url", "source_reference", "source_published_at", "eligibility")}
    base = {"source_id": source["id"], "external_id": rec["external_id"], "run_id": run_id, "url": rec.get("record_url") or rec["source_url"], "published_at": rec.get("source_published_at"), "content_hash": digest}
    raw = json.dumps(rec["raw"], default=str)

    async def record(status: str, opp: Any = None, dup: Any = None) -> None:
        await db.run(
            """insert into source_records (source_id, external_id, run_id, url, published_at, content_hash, raw, opportunity_id, duplicate_of, status, retrieved_at)
               values (%(source_id)s, %(external_id)s, %(run_id)s, %(url)s, %(published_at)s, %(content_hash)s, %(raw)s::text::jsonb, %(opp)s, %(dup)s, %(st)s, now())
               on conflict (source_id, external_id) do update set run_id = excluded.run_id, url = excluded.url, content_hash = excluded.content_hash, raw = excluded.raw,
                 opportunity_id = coalesce(excluded.opportunity_id, source_records.opportunity_id), duplicate_of = excluded.duplicate_of, status = excluded.status, error = null, retrieved_at = now()""",
            **base, raw=raw, opp=opp, dup=dup, st=status)

    if old and old["opportunity_id"]:
        opp = await db.one("select * from opportunities where id = %(i)s for update", i=old["opportunity_id"])
        assert opp
        changes = {k: [opp[k], v] for k, v in fields.items() if str(opp[k]) != str(v) and not (v is None and opp[k])}
        vals: dict[str, Any] = {k: v[1] for k, v in changes.items()}
        # Closed or withdrawn records keep the status a person gave them. A cancellation always goes to a person.
        if rec.get("cancelled") and opp["status"] in ("unverified_lead", "verified_active", "upcoming"):
            vals["status"] = "under_review"
            await db.val("select set_config('app.note', 'The source published a cancellation. A researcher must confirm it.', true)")
        elif opp["status"] == "verified_active" and {"closes_at", "title", "buyer_name"} & set(changes):
            vals |= {"status": "under_review", "verified_at": None, "verified_by": None}
            await db.val("select set_config('app.note', 'The source changed after we checked it.', true)")
        if vals:
            await db.update("opportunities", {"id": opp["id"]}, vals, "id")
            await db.run("insert into opportunity_history (opportunity_id, from_status, to_status, note, changes) values (%(i)s, %(f)s, %(t)s, 'Source updated', %(c)s::text::jsonb)",
                         i=opp["id"], f=opp["status"], t=vals.get("status", opp["status"]), c=json.dumps(changes, default=str))
        await record("imported", opp["id"])
        return "updated"

    dup = await db.val(
        """select id from opportunities where country_code = %(c)s and status <> 'archived' and buyer_name = %(b)s
             and ((%(r)s::text is not null and source_reference = %(r)s) or (extensions.similarity(title, %(t)s) > 0.9 and closes_at is not distinct from %(cl)s and left(description, 200) = left(%(d)s, 200))) limit 1""",
        c=rec["country_code"], b=rec["buyer_name"], r=rec.get("source_reference"), t=rec["title"], cl=rec.get("closes_at"), d=rec["description"])
    if dup:
        await record("duplicate", dup=dup)
        return "duplicate"
    await db.val("select set_config('app.note', %(n)s, true)", n="Imported from the official source" + (". It looks like a cancellation notice" if rec.get("cancelled") else ". It looks like news about an earlier tender, not a new one" if rec.get("news") else ""))
    row = await db.insert("opportunities", **fields, category=rec["category"], type=rec["type"], source_id=source["id"], confidence="medium",
                          status="under_review" if rec.get("cancelled") or rec.get("news") else source["import_as"])
    for s in await guess_sectors(db, f"{rec['title']} {rec['description']}"):
        await db.run("insert into opportunity_sectors values (%(o)s, %(s)s)", o=row["id"], s=s)
    for d in {d["url"]: d for d in rec.get("documents", [])}.values():
        await db.run("insert into opportunity_documents (opportunity_id, title, url, published_at) values (%(o)s, %(t)s, %(u)s, %(p)s)", o=row["id"], t=d["title"][:300], u=d["url"], p=d.get("published_at"))
    await record("imported", row["id"])
    return "created"


async def run_import(code: str) -> dict[str, Any]:
    async with transaction() as db:
        if not await db.val("select pg_try_advisory_xact_lock(hashtext('import:' || %(c)s))", c=code):
            raise conflict("already_running", "This import is already running.")
        source = await db.one("select * from data_sources where code = %(c)s", c=code)
        if not source or not source["import_enabled"] or source["importer"] not in IMPORTERS:
            raise conflict("import_off", "Importing is off for this source.")
        await must_be_open(db, source_id=source["id"])
        if await db.val("select 1 from source_import_runs where source_id = %(s)s and status = 'running' and started_at > now() - interval '1 hour'", s=source["id"]):
            raise conflict("already_running", "This import is already running.")
        run = await db.insert("source_import_runs", source_id=source["id"])
    counts = dict.fromkeys(("fetched", "created", "updated", "unchanged", "duplicates", "failed"), 0)
    error = None
    try:
        async for rec in IMPORTERS[source["importer"]](source["last_success_at"]):
            counts["fetched"] += 1
            try:
                if "error" in rec:
                    raise ValueError(rec["error"])
                async with transaction() as db:
                    outcome = await save_record(db, source, run["id"], rec)
                counts["duplicates" if outcome == "duplicate" else outcome] += 1
            except Exception as e:  # noqa: BLE001 - one bad record must not stop the rest
                counts["failed"] += 1
                async with transaction() as db:
                    await db.run(
                        """insert into source_records (source_id, external_id, run_id, url, content_hash, raw, status, error) values (%(s)s, %(e)s, %(r)s, %(u)s, 'failed', %(raw)s::text::jsonb, 'failed', %(err)s)
                           on conflict (source_id, external_id) do update set status = 'failed', error = excluded.error, run_id = excluded.run_id, retrieved_at = now()""",
                        s=source["id"], e=str(rec.get("external_id") or f"unknown-{counts['fetched']}"), r=run["id"], u=rec.get("source_url"), raw=json.dumps(rec.get("raw"), default=str), err=str(e)[:500])
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"[:500]
    status = "failed" if error and not counts["fetched"] else "partial" if error or counts["failed"] else "succeeded"
    async with transaction() as db:
        await db.update("source_import_runs", {"id": run["id"]}, {**counts, "status": status, "error": error, "finished_at": datetime.now(UTC)}, "id")
        await db.run(f"update data_sources set {'last_failure_at' if error else 'last_success_at'} = now() where id = %(i)s", i=source["id"])  # noqa: S608
    return {"run_id": run["id"], "status": status, "error": error, **counts}

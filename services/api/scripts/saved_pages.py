"""Saves what every visitor may see, so the website can show it while its backend is not online.

    uv run python -m scripts.saved_pages            # wording, lessons, legal texts, rules, figures and lists
    uv run python -m scripts.saved_pages --tenders  # the open listings as well

It asks the real API as a visitor without an account, so nothing private can end up in the files. A new public
page needs no change here: every address that answers without questions is saved, and so is each record in its list.
Run it only against a database without demo records.
"""
import argparse
import asyncio
import hashlib
import json
import re
from itertools import product
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx

from app.context import Ctx  # noqa: F401 - loads the settings before the app
from app.db import close_pool, open_pool, transaction
from app.main import app

OUT = Path(__file__).parents[3] / "packages" / "ui" / "src" / "saved"
ROOT = "/api/v1"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# These differ each time a database is made, although nothing a visitor reads has changed.
CLOCK = {"created_at", "updated_at", "published_at", "retrieved_at", "last_success_at", "first_published_at", "captured_at", "as_of", "ref"}
HERE = {"country_code", "country"}  # rules and papers are for South Africa until another country opens
LEAVE = {"/feed", "/opportunities", "/opportunities/stats", "/trade/route", "/support/info", "/meta/sitemap"}  # worked out by the website itself, or never saved


def questions(op: dict[str, Any]) -> list[str]:
    """What to ask an address: once for each choice it offers, such as each kind of rule. Lists are asked once, because the website filters them itself."""
    asked = [p for p in op.get("parameters", []) if p["in"] == "query"]
    if any(p["name"] == "page" for p in asked):
        asked = [p for p in asked if p["required"]]
    choices = []
    for p in asked:
        s = p["schema"]
        values = s.get("enum") or next((x["enum"] for x in s.get("anyOf", []) if "enum" in x), [])
        choices.append([f"{p['name']}={v}" for v in values] + ([] if p["required"] else [""]) if values else ["", f"{p['name']}=ZA"] if p["name"] in HERE else [""])
    return ["&".join(x for x in c if x) for c in product(*choices)]


async def collect() -> dict[str, Any]:
    found: dict[str, Any] = {}
    paths = {p.removeprefix(ROOT): item["get"] for p, item in app.openapi()["paths"].items() if "get" in item and p.startswith(ROOT)}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://saved") as client:
        async def ask(path: str) -> Any:
            r = await client.get(ROOT + path)
            if r.status_code == 200 and "json" in r.headers.get("content-type", ""):
                found[path] = r.json()
            elif r.status_code >= 500:
                raise SystemExit(f"{path} answered {r.status_code}")
            return found.get(path)

        async def records(path: str, answer: Any, kind: str | None = None) -> None:
            """Each record in a list that has a page of its own."""
            rows = answer.get("items") if isinstance(answer, dict) else answer
            for template in paths:
                one = re.fullmatch(re.escape(path) + (r"/\{kind\}" if kind else "") + r"/\{(\w+)\}", template)
                if one and isinstance(rows, list) and not template.startswith("/opportunities"):
                    for row in rows:
                        key = isinstance(row, dict) and (row.get(one[1]) or row.get("slug") or row.get("code") or row.get("id"))
                        if key:
                            await ask(f"{path}/{kind + '/' if kind else ''}{key}")

        for path, op in paths.items():
            if "{" in path or path in LEAVE or re.match(r"/(admin|desk|me|partner|research)(/|$)", path):
                continue
            for q in questions(op):
                size = "size=100" if path == "/content" else ""
                asked = f"{path}?{'&'.join(x for x in (q, size) if x)}" if q or size else path
                answer = await ask(asked)
                if answer is not None:
                    if asked != (short := f"{path}?{q}" if q else path):
                        found[short] = found.pop(asked)
                    await records(path, answer, q.removeprefix("kind=") if path == "/content" else None)
        meta = found["/meta"]
        for s in meta["sectors"]:
            await ask(f"/sectors/{s['code']}")
        for code in {c["country_code"] for c in found.get("/growth/compare", [])} | {c["code"] for c in meta["countries"]}:
            await ask(f"/growth/countries/{code}")
    # The website counts and lists the open listings itself, from the other file.
    for path, d in found.items():
        if path.startswith("/sectors/"):
            for k in ("opportunities", "funding"):
                d[k] = {"items": [], "total": 0, "page": 1, "size": d[k]["size"]}
        elif path.startswith("/gaps/"):
            d["found"] |= {"tenders": 0, "funding": 0}
        elif path.startswith("/growth/countries/"):
            d["open_opportunities"] = []
    for s in found.get("/growth/sectors", []):
        s["open_opportunities"] = 0
    return found


async def tenders() -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """Every open listing with its documents. Fields that say nothing are left out, to keep the file small."""
    async with transaction() as db:
        ids = {str(r["id"]): r["external_id"] for r in await db.all("select o.id, r.external_id from opportunities o join source_records r on r.opportunity_id = o.id and r.status = 'imported'")}
    rows = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://saved") as client:
        page = 1
        while True:
            d = (await client.get(f"{ROOT}/opportunities?size=100&page={page}")).raise_for_status().json()
            for card in d["items"]:
                o = (await client.get(f"{ROOT}/opportunities/{card['id']}")).raise_for_status().json()
                rows.append({k: v for k, v in o.items() if v not in (None, [], {}, "", False) and k not in CLOCK | {"history", "submitted_by", "submitted_by_org"}})
                for doc in rows[-1].get("documents", []):
                    doc.pop("published_at", None)
                if rows[-1].get("description") == rows[-1]["title"]:
                    rows[-1].pop("description")
            if page * d["size"] >= d["total"]:
                break
            page += 1
        sources = (await client.get(f"{ROOT}/opportunities/stats")).raise_for_status().json()["sources"]
    # What is the same for every listing of a source is written once.
    shared = ("source_name", "source_home", "attribution", "licence_url", "known_gaps")
    by = {o["source_id"]: {k: o[k] for k in shared if k in o} for o in rows}
    for o in rows:
        for k in shared:
            o.pop(k, None)
    return rows, [{**s, **next((b for b in by.items() if b[1]["source_name"] == s["name"]), ({}, {}))[1], "id": next((i for i, b in by.items() if b["source_name"] == s["name"]), None)} for s in sources], ids


def names(value: Any, out: dict[str, str]) -> None:
    """A database gives every record a random number. Here it follows from the record's own name, so links stay the same."""
    if isinstance(value, list):
        for x in value:
            names(x, out)
    elif isinstance(value, dict):
        own = value.get("id")
        if isinstance(own, str) and UUID.fullmatch(own) and own not in out:
            plain = UUID.sub("", json.dumps({k: v for k, v in value.items() if k not in CLOCK}, sort_keys=True))
            own_name = value.get("slug") or value.get("code")
            out[own] = str(uuid5(NAMESPACE_URL, f"{value.get('kind', '')}:{own_name}" if own_name else hashlib.sha256(plain.encode()).hexdigest()))
        for x in value.values():
            names(x, out)


def quiet(value: Any) -> Any:
    if isinstance(value, list):
        return [quiet(x) for x in value]
    return {k: quiet(v) for k, v in value.items() if k not in CLOCK} if isinstance(value, dict) else value


def steady(new: dict[str, Any], old: dict[str, Any]) -> dict[str, Any]:
    """An answer that only differs in its clock times keeps the earlier ones, so a file changes only when a page does."""
    return {k: old[k] if k in old and quiet(old[k]) == quiet(v) else v for k, v in sorted(new.items())}


def read(name: str) -> Any:
    return json.loads((OUT / name).read_text()) if (OUT / name).exists() else {}


def lines(d: dict[str, Any]) -> str:
    """One answer on each line, so a change is easy to read."""
    return "{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()) + "\n}\n"


async def main(with_tenders: bool) -> None:
    await open_pool()
    async with transaction() as db:
        if await db.val("select count(*) from auth.users"):
            raise SystemExit("This database has accounts in it. Use a fresh one: pnpm db:reset")
    pages = await collect()
    ids: dict[str, str] = {}
    # Sectors and provinces come first: their names decide the numbers that every other record points to.
    names(pages["/meta"], ids)
    names(pages, ids)
    if with_tenders:
        rows, sources, external = await tenders()
        ids |= {i: str(uuid5(NAMESPACE_URL, x)) for i, x in external.items()}
        names(sources, ids)
    swap = lambda v: json.loads(UUID.sub(lambda m: ids.get(m[0], m[0]), json.dumps(v)))  # noqa: E731
    OUT.mkdir(exist_ok=True)
    earlier = read("pages.json")
    if not pages.get("/growth/compare"):  # the World Bank could not be read this time, so its figures stay as they were
        pages |= {k: v for k, v in earlier.items() if k.startswith("/growth/")}
    (OUT / "pages.json").write_text(lines(steady(swap(pages), earlier)))
    print(f"{len(pages)} answers saved")
    if with_tenders:
        items = {o["id"]: o for o in swap(rows)}
        if not items:
            raise SystemExit("No open listings were found, so the earlier ones stay.")
        (OUT / "listings.json").write_text(lines({"sources": swap(sources), **steady(items, read("listings.json"))}))
        print(f"{len(items)} open listings saved")
    await close_pool()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--tenders", action="store_true")
    asyncio.run(main(a.parse_args().tenders))

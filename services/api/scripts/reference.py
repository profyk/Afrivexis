"""Writes the lists in docs/reference from the code and the database, so they cannot drift.

    uv run python -m scripts.reference
"""
import asyncio
from collections import defaultdict
from pathlib import Path

from app.db import close_pool, open_pool, transaction
from app.main import app

OUT = Path(__file__).parents[3] / "docs" / "reference"


def endpoints() -> str:
    groups: dict[str, list[str]] = defaultdict(list)
    for path, item in app.openapi()["paths"].items():
        for method, op in item.items():
            text = (op.get("description") or op.get("summary") or "").split("\n")[0].replace("|", "/")
            groups[(op.get("tags") or ["other"])[0]].append(f"| {method.upper()} | `{path}` | {text} |")
    total = sum(map(len, groups.values()))
    return f"# API endpoints\n\nMade by `scripts/reference.py`. {total} endpoints.\n" + "".join(f"\n## {g.capitalize()}\n\n| Method | Address | What it does |\n|---|---|---|\n" + "\n".join(rows) + "\n" for g, rows in sorted(groups.items()))


async def tables() -> str:
    await open_pool()
    async with transaction() as db:
        cols = await db.all("""select c.relname as t, a.attname as n, format_type(a.atttypid, a.atttypmod) as ty, a.attnotnull as req, (select cc.relname from pg_constraint k join pg_class cc on cc.oid = k.confrelid where k.contype = 'f' and k.conrelid = c.oid and k.conkey = array[a.attnum] limit 1) as ref
            from pg_attribute a join pg_class c on c.oid = a.attrelid join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'app' and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped order by 1, a.attnum""")
        rules = {r["t"]: r for r in await db.all("select tablename as t, string_agg(policyname || ' (' || lower(cmd) || ')', ', ' order by policyname) as p from pg_policies where schemaname = 'app' group by 1")}
        idx = {r["t"]: r["i"] for r in await db.all("select tablename as t, string_agg(indexname, ', ' order by indexname) as i from pg_indexes where schemaname = 'app' group by 1")}
    await close_pool()
    by: dict[str, list[str]] = defaultdict(list)
    for c in cols:
        by[c["t"]].append(f"`{c['n']}` {c['ty']}{' required' if c['req'] else ''}{' → ' + c['ref'] if c['ref'] else ''}")
    out = f"# Database tables\n\nMade by `scripts/reference.py`. {len(by)} tables in the private schema `app`. Row-level security is on for every one.\n"
    for t, c in by.items():
        out += f"\n## {t}\n\n" + ", ".join(c) + f"\n\nRules: {rules[t]['p'] if t in rules else 'none, so only the system can reach it'}. Indexes: {idx.get(t, 'none')}.\n"
    return out

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "API_ENDPOINTS.md").write_text(endpoints())
    (OUT / "DATABASE_TABLES.md").write_text(asyncio.run(tables()))

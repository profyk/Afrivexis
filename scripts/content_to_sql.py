"""Turns supabase/content/*.md, and the minerals guide that the website also carries, into the migrations that load the first version of each page.

After launch, pages change in the admin panel. This file only sets the starting point.
Run: python3 scripts/content_to_sql.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent / "supabase"


def q(v: object) -> str:
    return "null" if v is None else str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"


# One migration for each set of files. A new set gets a new migration, because a database never runs an old one again.
SETS = (("20261222000014_content.sql", "2026-12-22", ("lessons", "help", "legal", "guides")), ("20261223000191_money_lessons.sql", "2026-12-23", ("money",)), ("20261223000220_future_lessons.sql", "2026-12-23", ("future",)), ("20261223000252_minerals_guides.sql", "2026-12-23", ("minerals",)))
for target, opened, files in SETS:
    out = ["-- Made by scripts/content_to_sql.py from supabase/content. Edit the text there, not here.", "set search_path = app, extensions;"]
    for f in files:
        for n, part in enumerate(re.split(r"^=== ", (ROOT / "content" / f"{f}.md").read_text(), flags=re.M)[1:]):
            head, body = part.split("\n", 1)
            ident, title, summary, opts = (x.strip() for x in head.split(" | "))
            kind, slug = ident.split()
            o = dict(re.findall(r"(\w+)=(.+?)(?=\s\w+=|$)", opts))
            body, _, sources = body.partition("--- sources\n")
            legal, status = kind == "legal", o.get("status", "published")
            cols = {"kind": kind, "slug": slug, "title": title, "summary": summary, "body": body.strip(), "country_code": o.get("country"), "topic": o.get("topic"), "status": status,
                    "version": "draft-1" if legal else "1", "needs_legal_review": legal or kind == "guide", "authority": o.get("authority"), "minutes": int(o["min"]) if "min" in o else None, "sort": int(o.get("sort", n))}
            vals = ", ".join("true" if v is True else "false" if v is False else q(v) for v in cols.values())
            out.append(f"insert into app.articles ({', '.join(cols)}, published_at) values ({vals}, {'now()' if status == 'published' else 'null'});")
            for i, s in enumerate(x for x in sources.strip().split("\n") if x):
                t, p, u = (x.strip() for x in s.split(" | "))
                out.append(f"insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, {q(t)}, {q(p)}, {q(u)}, {q(opened)}, {i} from app.articles where kind = {q(kind)} and slug = {q(slug)};")
    (ROOT / "migrations" / target).write_text("\n".join(out) + "\n")

# The minerals guide. The website carries the same file, so people can read it before the backend is online.
guide = json.loads((ROOT.parent / "packages/ui/src/lib/minerals.json").read_text())


def j(v: object) -> str:
    return q(json.dumps(v, ensure_ascii=False)) + "::jsonb"


out = ["-- Made by scripts/content_to_sql.py from packages/ui/src/lib/minerals.json. Edit the text there, not here.", "set search_path = app, extensions;"]
for n, m in enumerate(guide["minerals"]):
    words = ", ".join(q(m[k]) for k in ("slug", "name", "also", "kind", "find", "looks", "tell"))
    out.append(f"insert into app.minerals (slug, name, also, kind, find, looks, tell, uses, mined, careful, pictures, sources, checked_on, sort) values ({words}, array[{', '.join(q(u) for u in m['uses'])}], {q(m['mined'])}, {q(m['careful'])}, {j(m['pictures'])}, {j(m['sources'])}, {q(guide['checked_on'])}, {n * 10});")
    for i, p in enumerate(m["places"]):
        out.append(f"insert into app.mineral_places (mineral, country_code, place, note, source_url, sort) values ({', '.join(q(v) for v in (m['slug'], p['country_code'], p['place'], p['note'], p['source_url'], i * 10))});")
for r in guide["rules"]:
    cols = ("code", "topic", "country_code", "title", "body", "source_url", "check_again_on", "sort")
    out.append(f"insert into app.trade_rules (audience, checked_on, {', '.join(cols)}) values ('both', {q(guide['checked_on'])}, {', '.join(q(r[c]) for c in cols)});")
(ROOT / "migrations" / "20261223000251_minerals_content.sql").write_text("\n".join(out) + "\n")

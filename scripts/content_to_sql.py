"""Turns supabase/content/*.md into the migration that loads the first version of each page.

After launch, pages change in the admin panel. This file only sets the starting point.
Run: python3 scripts/content_to_sql.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent / "supabase"


def q(v: object) -> str:
    return "null" if v is None else str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"


out = ["-- Made by scripts/content_to_sql.py from supabase/content. Edit the text there, not here.", "set search_path = app, extensions;"]
for f in ("lessons", "help", "legal", "guides"):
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
            out.append(f"insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, {q(t)}, {q(p)}, {q(u)}, '2026-12-22', {i} from app.articles where kind = {q(kind)} and slug = {q(slug)};")
(ROOT / "migrations" / "20261222000014_content.sql").write_text("\n".join(out) + "\n")

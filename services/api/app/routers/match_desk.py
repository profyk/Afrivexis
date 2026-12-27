"""How well the matching works, for our own team. Totals and the words of needs only: no business is named, and nobody can move a match up or down here."""
import re
import unicodedata
from typing import Annotated

from fastapi import APIRouter
from pydantic import Field

from ..context import User
from ..errors import conflict, invalid, not_found
from .common import In, Page, Size

router = APIRouter(prefix="/admin/matching", tags=["business matching"])
MOST = 5000  # the match worker looks for all of them in every text
SINCE = "created_at > now() - interval '30 days'"


class WordIn(In):
    word: Annotated[str, Field(min_length=2, max_length=60)]
    means: Annotated[str, Field(min_length=2, max_length=40)]


@router.get("")
async def quality(ctx: User):
    await ctx.require_staff("taxonomy.edit")
    async with ctx.db.system() as db:
        numbers = await db.one(f"""select
              (select count(*) from business_needs where {SINCE}) as needs,
              (select count(distinct n.id) from business_needs n join business_matches m on m.need_id = n.id where n.{SINCE}) as needs_matched,
              (select count(distinct m.need_id) from business_matches m join business_needs n on n.id = m.need_id and n.{SINCE} where m.near = 'abroad' and m.state = 'open' and not exists (select 1 from business_matches c where c.need_id = m.need_id and c.near <> 'abroad' and c.state = 'open')) as only_abroad,
              (select count(*) from business_matches where {SINCE}) as matches,
              (select count(*) from business_matches where {SINCE} and closeness = 'close') as close,
              (select count(*) from connections where match_id is not null and {SINCE}) as asked,
              (select count(*) from connections where match_id is not null and {SINCE} and status = 'accepted') as talking,
              (select count(distinct c.id) from connections c join deal_stages d on d.connection_id = c.id and d.stage = 'won' where c.match_id is not null and c.{SINCE}) as won,
              (select count(*) from match_feedback where {SINCE} and helpful) as helpful,
              (select count(*) from match_feedback where {SINCE} and not helpful) as not_helpful""")  # noqa: S608
        reasons = await db.all(f"select reason, count(*) as n, round(avg(points))::int as points from match_feedback where not helpful and reason is not null and {SINCE} group by reason order by n desc")  # noqa: S608
        nobody = await db.all("""select n.id, n.title, n.kind, n.country_code, n.created_at, exists (select 1 from business_matches m where m.need_id = n.id and m.state = 'open') as abroad from business_needs n where n.state = 'open' and n.visibility <> 'private' and n.expires_on >= current_date
            and not exists (select 1 from business_matches m where m.need_id = n.id and m.state = 'open' and m.near <> 'abroad') order by n.created_at desc limit 50""")
        worker = await db.one("""select count(*) filter (where free_at < 'infinity') as waiting, count(*) filter (where free_at = 'infinity') as gave_up,
            coalesce(extract(epoch from now() - min(queued_at) filter (where free_at < 'infinity')), 0)::int as oldest_seconds from match_queue""")
    return {"numbers": numbers, "reasons": reasons, "nobody": nobody, "worker": worker}


@router.get("/words")
async def words(ctx: User, q: Annotated[str, Field(max_length=60)] = "", page: Page = 1, size: Size = 20):
    await ctx.require_staff("taxonomy.edit")
    async with ctx.db.system() as db:
        return await db.page("select word as id, word, means, count(*) over() as total_ from match_words where %(q)s = '' or strpos(word, lower(%(q)s)) > 0 or strpos(means, replace(lower(%(q)s), ' ', '_')) > 0 order by means, word", page, size, q=q.strip())


@router.put("/words")
async def teach(body: WordIn, ctx: User):
    """Says that a word means the same as another. The match worker reads everything again within a day."""
    await ctx.require_staff("taxonomy.edit")
    word = " ".join(body.word.lower().split())
    bare = "".join(c for c in unicodedata.normalize("NFKD", body.means.lower()) if not unicodedata.combining(c))
    means = re.sub(r"[\s_-]+", "_", bare).strip("_")
    if not re.fullmatch(r"[a-z_]{2,40}", means):
        raise invalid("means", "Use letters and spaces only, for example solar pump.")
    if len(word) < 2 or not any(c.isalpha() for c in word):
        raise invalid("word", "Write a word or a few words.")
    async with ctx.db.system() as db:
        before = await db.val("select means from match_words where word = %(w)s", w=word)
        if before is None and await db.val("select count(*) from match_words") >= MOST:
            raise conflict("full", "The list is full. Remove words that nobody uses first.")
        await db.run("insert into match_words (word, means) values (%(w)s, %(m)s) on conflict (word) do update set means = excluded.means", w=word, m=means)
    await ctx.audit("matching.word", changes={"word": word, "means": means, "before": before})
    return {"word": word, "means": means}


@router.delete("/words/{word:path}")
async def forget(word: str, ctx: User):
    await ctx.require_staff("taxonomy.edit")
    async with ctx.db.system() as db:
        if not await db.run("delete from match_words where word = %(w)s", w=word):
            raise not_found("This word")
    await ctx.audit("matching.word_removed", changes={"word": word})
    return {"ok": True}

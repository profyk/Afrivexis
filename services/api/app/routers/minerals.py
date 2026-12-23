"""Africa's minerals: what each one looks like, where it is found, what it is used for, and what the law says to a person who finds one."""
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter
from pydantic import Field

from .. import kept
from ..context import Public, User
from ..errors import invalid, not_found
from .common import AFRICA, In, Reason
from .trade import CURRENT, Link

router = APIRouter(prefix="/minerals", tags=["minerals"])
desk = APIRouter(prefix="/desk/minerals", tags=["minerals"])
Code = Annotated[str, Field(pattern="^[A-Z]{2}$")]
Words = Annotated[str, Field(min_length=10, max_length=1500)]
TOPICS = ["minerals_find", "minerals_start", "invention"]


@router.get("")
async def guide(ctx: Public) -> dict[str, Any]:
    """The whole guide in one answer, in the same shape as packages/ui/src/lib/minerals.json. It is small, and a phone can keep it."""
    await ctx.feature("minerals")

    async def work() -> dict[str, Any]:
        async with ctx.db.system() as db:  # the guide is public
            minerals = await db.all("""select m.slug, m.name, m.also, m.kind, m.find, m.looks, m.tell, m.uses, m.mined, m.careful, m.pictures, m.sources, m.checked_on,
                coalesce((select jsonb_agg(jsonb_build_object('country_code', p.country_code, 'place', p.place, 'note', p.note, 'source_url', p.source_url) order by p.sort, p.country_code) from mineral_places p where p.mineral = m.slug), '[]') as places
                from minerals m where m.active order by m.sort, m.name""")
            rules = await db.all(f"select code, topic, country_code, title, body, source_url, checked_on from trade_rules where {CURRENT} and topic = any(%(t)s) order by sort, title", t=TOPICS)  # noqa: S608
        return {"checked_on": max((m["checked_on"] for m in minerals), default=None), "minerals": minerals, "rules": rules}

    return await kept.keep(("minerals",), work)


# ---------- Staff keep it right ----------
class MineralIn(In):
    name: Annotated[str, Field(min_length=2, max_length=80)]
    also: Annotated[str, Field(max_length=200)] = ""
    kind: Literal["precious", "gem", "metal", "energy", "everyday", "care"]
    looks: Words
    tell: Words
    uses: Annotated[list[Annotated[str, Field(min_length=2, max_length=120)]], Field(min_length=1, max_length=12)]
    mined: Words
    careful: Annotated[str, Field(max_length=1500)] = ""
    active: bool = True
    note: Reason


class PlaceIn(In):
    place: Annotated[str, Field(min_length=2, max_length=300)]
    place_note: Annotated[str, Field(max_length=300)] = ""
    source_url: Link
    note: Reason


@desk.get("")
async def everything(ctx: User):
    await ctx.require_staff("content.publish")
    return await ctx.db.all("""select m.*, coalesce((select jsonb_agg(to_jsonb(p) order by p.sort, p.country_code) from mineral_places p where p.mineral = m.slug), '[]') as places from minerals m order by m.sort, m.name""")


@desk.put("/{slug}")
async def change(slug: str, body: MineralIn, ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if not await db.update("minerals", {"slug": slug}, {**body.model_dump(exclude={"note"}), "checked_on": date.today(), "updated_by": ctx.uid}, "slug"):
            raise not_found("This mineral")
    await ctx.audit("minerals.changed", target=("mineral", slug), changes={"active": body.active}, reason=body.note)
    kept.reset()
    return {"ok": True}


@desk.put("/{slug}/places/{country}")
async def put_place(slug: str, country: Code, body: PlaceIn, ctx: User):
    await ctx.require_staff("content.publish")
    if country not in AFRICA:
        raise invalid("country", "Choose a country in Africa.")
    async with ctx.db.system() as db:
        if not await db.val("select 1 from minerals where slug = %(s)s", s=slug):
            raise not_found("This mineral")
        await db.run("""insert into mineral_places (mineral, country_code, place, note, source_url) values (%(m)s, %(c)s, %(p)s, %(n)s, %(u)s)
            on conflict (mineral, country_code) do update set place = excluded.place, note = excluded.note, source_url = excluded.source_url""", m=slug, c=country, p=body.place, n=body.place_note, u=body.source_url)
    await ctx.audit("minerals.place", target=("mineral", f"{slug}:{country}"), reason=body.note)
    kept.reset()
    return {"ok": True}


@desk.delete("/{slug}/places/{country}")
async def drop_place(slug: str, country: Code, note: Reason, ctx: User):
    await ctx.require_staff("content.publish")
    async with ctx.db.system() as db:
        if not await db.run("delete from mineral_places where mineral = %(m)s and country_code = %(c)s", m=slug, c=country):
            raise not_found("This place")
    await ctx.audit("minerals.place_removed", target=("mineral", f"{slug}:{country}"), reason=note)
    kept.reset()
    return {"ok": True}

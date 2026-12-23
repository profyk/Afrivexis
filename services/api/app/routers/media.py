"""Which pictures and videos the public may see, and who may add them where."""
from typing import Any, Literal
from uuid import UUID

from .. import pictures
from ..context import Ctx
from ..errors import not_found

PLACE = Literal["company", "offering", "opportunity", "story", "project", "showcase", "produce"]
PERMISSION = {"opportunity": "opps.submit", "project": "projects.manage"}  # everything else: company.edit
SHOW = "m.id, m.kind, m.about, m.path, m.width, m.height, m.size_bytes, m.small_bytes, m.provider, m.video_id, m.seconds, m.offering_id, m.stage"
WHERE = {"company": "m.organisation_id = %(i)s and num_nonnulls(m.story_id, m.opportunity_id, m.offering_id, m.produce_id, m.project_id, m.showcase_id) = 0", "product": "m.offering_id = %(i)s", "products": "m.organisation_id = %(i)s and m.offering_id is not null", "opportunity": "m.opportunity_id = %(i)s", "story": "m.story_id = %(i)s", "showcase": "m.showcase_id = %(i)s", "produce": "m.produce_id = %(i)s"}


def public_picture(m: dict[str, Any]) -> dict[str, Any]:
    path = m.pop("path")
    return {**m, "url": pictures.address(path) if path else None, "small": pictures.address(path, small=True) if path else None}


async def shown(ctx: Ctx, place: str, target: UUID) -> list[dict[str, Any]]:
    """Only what a person approved. The page around it has already decided that the visitor may read it."""
    if not await ctx.on("media"):
        return []
    async with ctx.db.system() as db:
        return [public_picture(m) for m in await db.all(f"select {SHOW} from app.media m where m.status = 'shown' and {WHERE[place]} order by m.sort, m.created_at limit 200", i=target)]  # noqa: S608


async def place_of(ctx: Ctx, org: UUID, place: PLACE, target: UUID) -> dict[str, UUID]:
    """The columns that say where a picture belongs, once the person may change that place."""
    await ctx.require(org, PERMISSION.get(place, "company.edit"))
    if place == "company":
        return {}
    table, column = {"offering": ("company_offerings", "organisation_id"), "opportunity": ("opportunities", "submitted_by_org"), "story": ("stories", "organisation_id"), "project": ("projects", "case when client_org = %(o)s then client_org else contractor_org end"), "showcase": ("showcases", "organisation_id"), "produce": ("farm_produce", "organisation_id")}[place]
    async with ctx.db.system() as db:
        if not await db.val(f"select 1 from {table} where id = %(t)s and {column} = %(o)s", t=target, o=org):  # noqa: S608
            raise not_found("This post")
    return {f"{place}_id": target}


def at(where: dict[str, UUID]) -> str:
    """The condition for one place, to go with the values from place_of. A picture on a job counts there, also when it is in the gallery."""
    return " and ".join(f"{c} = %({c})s" for c in where) or "num_nonnulls(story_id, opportunity_id, offering_id, produce_id, project_id, showcase_id) = 0"

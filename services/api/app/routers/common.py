from typing import Annotated, Any
from uuid import UUID

from fastapi import Query
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..africa import AFRICA as MEMBER_STATES
from ..db import Db
from ..errors import ApiError, invalid

AFRICA = frozenset(code for region in MEMBER_STATES.values() for code in region)
Page = Annotated[int, Query(ge=1, le=1000)]
Size = Annotated[int, Query(ge=1, le=100)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50000)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https?://[^\s<>\"]+$", max_length=2000)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]


class In(BaseModel):
    """Unknown fields are refused, so nobody can slip in a column they should not set."""
    model_config = ConfigDict(extra="forbid")

    def given(self, *skip: str) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True, exclude=set(skip))


async def entitlement(db: Db, key: str, *, org: Any = None, user: Any = None) -> int:
    """The allowance on the current plan. Free plans apply when there is no subscription."""
    async with db.system():
        return int(await db.val(
            """select coalesce((select e.value from subscriptions s join plan_entitlements e on e.plan_code = s.plan_code and e.key = %(k)s
                 where s.status = 'active' and (s.ends_at is null or s.ends_at > now()) and (s.organisation_id = %(o)s or s.user_id = %(u)s) limit 1),
               (select value from plan_entitlements where plan_code = %(free)s and key = %(k)s), 0)""",
            k=key, o=org, u=user, free="business_free" if org else "explorer") or 0)


async def included(ctx: Any, key: str, *, org: Any = None) -> bool:
    """Whether a paid extra is open. Everyone has the extras until paid plans go on sale. A person's own plan also covers their one-person business."""
    if not await ctx.on("billing"):
        return True
    return bool((org and await entitlement(ctx.db, key, org=org)) or await entitlement(ctx.db, key, user=ctx.uid))


async def need_plan(ctx: Any, key: str, text: str, *, org: Any = None) -> None:
    if not await included(ctx, key, org=org):
        raise ApiError(402, "plan_limit", text)


async def region_ok(db: Db, country: str | None, region: UUID | None) -> None:
    """A province belongs to one country, so nobody is found in Gauteng and Kenya at once."""
    if region and not await db.val("select 1 from country_regions where id = %(r)s and country_code = %(c)s", r=region, c=country):
        raise invalid("region_id", "Choose a province or region of the country.")

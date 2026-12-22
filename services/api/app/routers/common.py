from typing import Annotated, Any

from fastapi import Query
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..db import Db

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

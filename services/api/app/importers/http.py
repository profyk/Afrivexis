"""Patient requests to official services, which are often slow or briefly unavailable."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

BRIEF = {429, 502, 503, 504}  # worth asking again
WAITS = (5, 15, 45)


async def get(client: httpx.AsyncClient, url: str, params: dict[str, Any]) -> httpx.Response:
    """Asks up to four times. Returns the last answer, which can still be an error."""
    for wait in (*WAITS, None):
        try:
            r = await client.get(url, params=params)
            if r.status_code not in BRIEF or wait is None:
                return r
        except httpx.TransportError:
            if wait is None:
                raise
        await asyncio.sleep(wait)
    raise AssertionError("unreachable")

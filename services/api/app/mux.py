"""Videos that merchants upload. The browser sends the file straight to Mux, which stores and plays it. We keep only its numbers."""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any

import httpx

from .config import settings
from .errors import ApiError

API = "https://api.mux.com/video/v1"


async def call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """None means that Mux does not have it, or no longer."""
    s = settings()
    async with httpx.AsyncClient(timeout=30, auth=(s.mux_token_id, s.mux_token_secret)) as c:
        r = await c.request(method, API + path, json=body)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()["data"] if r.content else {}


async def new_upload(media: Any, origin: str) -> tuple[str, str]:
    """A private address that takes one file. It stays open for a day, because a large video takes long on a slow connection."""
    try:
        up = await call("POST", "/uploads", {"cors_origin": origin, "timeout": 86400, "new_asset_settings": {"inputs": [{"generated_subtitles": [{"language_code": "auto", "name": "Automatic captions"}]}], "playback_policies": ["public"], "video_quality": "basic", "max_resolution_tier": "1080p", "passthrough": str(media)}})
    except httpx.HTTPError as e:
        raise ApiError(503, "videos_unavailable", "Video upload does not work right now. Try again later, or add a YouTube or Vimeo link.") from e
    if not up:
        raise ApiError(503, "videos_unavailable", "Video upload does not work right now. Try again later, or add a YouTube or Vimeo link.")
    return up["id"], up["url"]


async def forget(upload: str) -> None:
    """Deletes the video that came from an upload, or stops the upload when nothing arrived yet."""
    up = await call("GET", f"/uploads/{upload}")
    if up and up.get("asset_id"):
        await call("DELETE", f"/assets/{up['asset_id']}")
    elif up and up.get("status") == "waiting":
        await call("PUT", f"/uploads/{upload}/cancel")


def check(headers: Any, body: bytes) -> None:
    parts = dict(p.split("=", 1) for p in headers.get("mux-signature", "").split(",") if "=" in p)
    stamp = parts.get("t", "")
    want = hmac.new(settings().mux_webhook_secret.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    if not stamp.isdecimal() or abs(time.time() - int(stamp)) > 300 or not hmac.compare_digest(want.encode(), parts.get("v1", "").encode()):
        raise ApiError(401, "bad_signature", "The signature is not valid.")

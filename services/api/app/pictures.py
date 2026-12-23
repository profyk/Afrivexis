"""Pictures from members. Each one is read, turned the right way up and drawn again as WebP in two sizes.

The original file is never stored. Hidden data such as the place where a photo was taken goes with it."""
from __future__ import annotations

import asyncio
import io
import uuid
from typing import Any

import httpx
from PIL import Image, ImageOps

from .config import settings
from .errors import ApiError, invalid
from .files import storage_headers

LARGE, SMALL = 2400, 640  # longest side in pixels
Image.MAX_IMAGE_PIXELS = 60_000_000
_two = asyncio.Semaphore(2)  # large photos need memory, so only two are read at a time


def draw(data: bytes) -> tuple[bytes, bytes, int, int]:
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as raw:
            if raw.width * raw.height > Image.MAX_IMAGE_PIXELS:  # type: ignore[operator]
                raise invalid("file", "This picture is too large. Use one with at most 60 million pixels.")
            raw.draft("RGB", (LARGE * 2, LARGE * 2))  # a quicker way to read very large JPEG photos
            img = ImageOps.exif_transpose(raw)
            img = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    except ApiError:
        raise
    except Exception as e:  # damaged or dressed-up files fail in many ways
        raise invalid("file", "We could not read this picture. Use a JPG, PNG or WebP file.") from e
    if min(img.size) < 200:
        raise invalid("file", "This picture is too small. Use one that is at least 200 pixels on each side.")
    out, sizes = [], []
    for side, quality in ((LARGE, 84), (SMALL, 70)):
        img.thumbnail((side, side), Image.Resampling.LANCZOS)
        sizes.append(img.size)
        clean = Image.new(img.mode, img.size)
        clean.paste(img)
        buffer = io.BytesIO()
        clean.save(buffer, "WEBP", quality=quality, method=4)
        out.append(buffer.getvalue())
    return out[0], out[1], *sizes[0]


async def put(name: str, body: bytes) -> None:
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{settings().supabase_url}/storage/v1/object/{settings().media_bucket}/{name}", content=body, headers={**storage_headers(), "content-type": "image/webp", "cache-control": "max-age=31536000"})
    if r.status_code >= 300:
        raise ApiError(503, "storage_unavailable", "The picture could not be saved. Please try again later.")


async def save(data: bytes, org: Any) -> dict[str, Any]:
    if not settings().pictures_enabled:
        raise ApiError(503, "pictures_off", "Pictures cannot be saved yet.")
    async with _two:
        large, small, width, height = await asyncio.to_thread(draw, data)
    path = f"{org}/{uuid.uuid4().hex}"
    await put(f"{path}.webp", large)
    await put(f"{path}-small.webp", small)
    return {"path": path, "width": width, "height": height, "size_bytes": len(large), "small_bytes": len(small)}


def address(path: str, small: bool = False) -> str:
    return f"{settings().supabase_url}/storage/v1/object/public/{settings().media_bucket}/{path}{'-small' if small else ''}.webp"

"""Pictures from members. Each one is read, turned the right way up and drawn again as WebP in two sizes.

The original file is never stored. Hidden data such as the place where a photo was taken goes with it."""
from __future__ import annotations

import asyncio
import io
import uuid
from typing import Any

import httpx
from PIL import Image, ImageFilter, ImageOps, ImageStat

from .config import settings
from .errors import ApiError, invalid
from .files import storage_headers

LARGE, SMALL = 2400, 640  # longest side in pixels
Image.MAX_IMAGE_PIXELS = 60_000_000
_two = asyncio.Semaphore(2)  # large photos need memory, so only two are read at a time


def judge(img: Image.Image) -> tuple[str | None, list[str]]:
    """A short number for how the picture looks, and what is poor about it. Copies in another size or quality get nearly the same number."""
    grey = Image.new("RGB", img.size, "white")
    grey.paste(img, mask=img.getchannel("A") if "A" in img.getbands() else None)
    grey = grey.convert("L")
    light = ImageStat.Stat(grey)
    if light.stddev[0] < 6:
        return None, ["blank"]  # plain pictures all look alike, so they are never compared
    tiny = grey.resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    bits = "".join("1" if tiny[y * 9 + x] > tiny[y * 9 + x + 1] else "0" for y in range(8) for x in range(8))
    edges = grey.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128)).crop((1, 1, grey.width - 1, grey.height - 1))  # the filter leaves the border as it was
    poor = ["dark"] if light.mean[0] < 28 else ["blurred"] if ImageStat.Stat(edges).var[0] < 12 else []
    return bits if 8 <= bits.count("1") <= 56 else None, poor


def draw(data: bytes) -> tuple[bytes, bytes, int, int, str | None, list[str]]:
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
    return out[0], out[1], *sizes[0], *judge(img)


async def redraw(data: bytes) -> tuple[Any, ...]:
    """Two at a time, because drawing takes much memory."""
    async with _two:
        return await asyncio.to_thread(draw, data)


async def put(name: str, body: bytes) -> None:
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{settings().supabase_url}/storage/v1/object/{settings().media_bucket}/{name}", content=body, headers={**storage_headers(), "content-type": "image/webp", "cache-control": "max-age=31536000"})
    if r.status_code >= 300:
        raise ApiError(503, "storage_unavailable", "The picture could not be saved. Please try again later.")


async def save(data: bytes, org: Any) -> tuple[dict[str, Any], list[str]]:
    """The columns for the record, and what is poor about the picture."""
    if not settings().pictures_enabled:
        raise ApiError(503, "pictures_off", "Pictures cannot be saved yet.")
    large, small, width, height, look, poor = await redraw(data)
    path = f"{org}/{uuid.uuid4().hex}"
    await put(f"{path}.webp", large)
    await put(f"{path}-small.webp", small)
    return {"path": path, "width": width, "height": height, "size_bytes": len(large), "small_bytes": len(small), "look": look}, poor


def address(path: str, small: bool = False) -> str:
    return f"{settings().supabase_url}/storage/v1/object/public/{settings().media_bucket}/{path}{'-small' if small else ''}.webp"

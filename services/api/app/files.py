"""Uploads: type check, virus scan, private storage, short-lived links. Off until a scanner is set."""
from __future__ import annotations

import asyncio
import hashlib
import re
import struct
import uuid
from typing import Any

import httpx

from .config import settings
from .errors import ApiError, invalid

TYPES = {  # extension -> (mime, leading bytes)
    "pdf": ("application/pdf", [b"%PDF-"]),
    "png": ("image/png", [b"\x89PNG\r\n\x1a\n"]),
    "jpg": ("image/jpeg", [b"\xff\xd8\xff"]),
    "jpeg": ("image/jpeg", [b"\xff\xd8\xff"]),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", [b"PK\x03\x04"]),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", [b"PK\x03\x04"]),
}
IMAGES = {"png", "jpg", "jpeg"}


def check_type(filename: str, data: bytes, images_only: bool = False) -> tuple[str, str]:
    name = re.sub(r"[^\w .()-]", "_", filename.replace("\\", "/").split("/")[-1])[-120:] or "file"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    allowed = IMAGES if images_only else set(TYPES)
    if ext not in allowed or not any(data.startswith(m) for m in TYPES[ext][1]):
        raise invalid("file", "Use a " + ", ".join(sorted(allowed)) + " file.")
    if len(data) > settings().max_upload_mb * 1024 * 1024:
        raise invalid("file", f"Files can be up to {settings().max_upload_mb} MB.")
    return name, TYPES[ext][0]


async def scan(data: bytes) -> None:
    """ClamAV INSTREAM. Any answer other than a clean one refuses the file."""
    s = settings()
    try:
        async with asyncio.timeout(60):
            reader, writer = await asyncio.open_connection(s.clamav_host, s.clamav_port)
            writer.write(b"zINSTREAM\0")
            for i in range(0, len(data), 65536):
                chunk = data[i : i + 65536]
                writer.write(struct.pack("!I", len(chunk)) + chunk)
            writer.write(struct.pack("!I", 0))
            await writer.drain()
            answer = (await reader.read(4096)).decode(errors="replace").strip("\0\n ")
            writer.close()
    except (OSError, TimeoutError) as e:
        raise ApiError(503, "scan_unavailable", "Files cannot be checked right now. Please try again later.") from e
    if not answer.endswith("OK") or "FOUND" in answer:
        raise invalid("file", "This file did not pass our virus check, so it was not saved.")


def storage_headers() -> dict[str, str]:
    return {"apikey": settings().supabase_secret_key, "authorization": f"Bearer {settings().supabase_secret_key}"}


async def store(data: bytes, mime: str, folder: str) -> tuple[str, str]:
    path = f"{folder}/{uuid.uuid4().hex}"
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{settings().supabase_url}/storage/v1/object/{settings().storage_bucket}/{path}", content=data, headers={**storage_headers(), "content-type": mime})
    if r.status_code >= 300:
        raise ApiError(503, "storage_unavailable", "The file could not be saved. Please try again later.")
    return path, hashlib.sha256(data).hexdigest()


async def link(file: dict[str, Any], seconds: int = 60) -> str:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{settings().supabase_url}/storage/v1/object/sign/{settings().storage_bucket}/{file['path']}", json={"expiresIn": seconds}, headers=storage_headers())
    if r.status_code >= 300:
        raise ApiError(503, "storage_unavailable", "The file could not be opened. Please try again later.")
    return f"{settings().supabase_url}/storage/v1{r.json()['signedURL']}&download={file['filename'].replace(' ', '%20')}"


async def remove(paths: list[str], bucket: str | None = None) -> None:
    if paths and settings().supabase_secret_key:
        async with httpx.AsyncClient(timeout=60) as c:
            (await c.request("DELETE", f"{settings().supabase_url}/storage/v1/object/{bucket or settings().storage_bucket}", json={"prefixes": paths}, headers=storage_headers())).raise_for_status()


async def delete_sign_in(user_id: str) -> None:
    if settings().supabase_secret_key:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.delete(f"{settings().supabase_url}/auth/v1/admin/users/{user_id}", headers=storage_headers())
            if r.status_code not in (200, 204, 404):
                r.raise_for_status()


async def make_sign_in(email: str, password: str, name: str) -> str:
    """For an invited colleague. The invitation reached their inbox, so the address counts as confirmed."""
    if not settings().supabase_secret_key:
        raise ApiError(503, "sign_in_unavailable", "Accounts can’t be made right now. Please try again later.")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(f"{settings().supabase_url}/auth/v1/admin/users", headers=storage_headers(), json={"email": email, "password": password, "email_confirm": True, "user_metadata": {"display_name": name}})
    if r.status_code == 422:
        raise invalid("password", "Choose a stronger password that you don’t use anywhere else.")
    if r.status_code >= 300:
        raise ApiError(503, "sign_in_unavailable", "Your account could not be made. Please try again later.")
    return r.json()["id"]

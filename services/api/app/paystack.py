"""Paystack takes the payments. People type their card or bank details on its own page, so those never reach us.

An answer is one of three things: it worked, Paystack said no (`Refused`), or we don't know (`Unsure`).
"We don't know" is never treated as "no", because the money may have moved."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlsplit

import httpx

from .config import settings
from .errors import ApiError


class Refused(Exception):
    """Paystack understood the request and said no."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Unsure(Exception):
    """No clear answer: the connection broke or Paystack had a fault."""


async def call(method: str, path: str, body: dict[str, Any] | None = None, params: dict[str, Any] | None = None) -> Any:
    s = settings()
    try:
        async with httpx.AsyncClient(timeout=25) as c:
            r = await c.request(method, s.paystack_url + path, json=body, params=params, headers={"authorization": f"Bearer {s.paystack_secret_key}"})
            answer = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise Unsure(type(e).__name__) from e
    if r.status_code >= 500 or r.status_code in (408, 429) or not isinstance(answer, dict):
        raise Unsure(f"HTTP {r.status_code}")
    if r.status_code >= 400 or not answer.get("status"):
        raise Refused(str(answer.get("message") or "Refused")[:300], r.status_code)
    return answer.get("data") or {}


async def start(reference: str, amount: int, currency: str, email: str, back: str, cancel: str, card_only: bool) -> str:
    """The address of the page where this person pays. A plan that renews by itself needs a card, because a bank payment can't be repeated."""
    data = await call("POST", "/transaction/initialize", {"reference": reference, "amount": str(amount), "currency": currency, "email": email, "callback_url": back, "channels": ["card"] if card_only else ["card", "eft", "capitec_pay"], "metadata": json.dumps({"cancel_action": cancel})})
    url = str(data.get("authorization_url"))
    if settings().is_live and (urlsplit(url).scheme, urlsplit(url).hostname) != ("https", "checkout.paystack.com"):
        raise Unsure("Unexpected payment address")
    return url


async def verify(reference: str) -> dict[str, Any] | None:
    """What Paystack knows about a payment. None means it never heard of it."""
    try:
        return await call("GET", f"/transaction/verify/{reference}")
    except Refused as e:
        if e.status == 404 or "not found" in str(e).lower():
            return None
        raise Unsure(str(e)) from e  # for example a wrong key: it says nothing about the payment


async def charge(reference: str, amount: int, currency: str, email: str, token: str) -> None:
    """Takes money from a saved card. Ask `verify` afterwards what came of it."""
    await call("POST", "/transaction/charge_authorization", {"reference": reference, "amount": str(amount), "currency": currency, "email": email, "authorization_code": token})


async def refund(reference: str, payment: str, amount: int) -> dict[str, Any]:
    """Paystack takes each refund reference once, so asking twice can't pay twice."""
    try:
        return await call("POST", "/refund", {"transaction": payment, "amount": amount, "reference": reference})
    except Refused as e:
        if e.status == 409 and (found := await find_refund(reference)):
            return found
        raise


async def find_refund(reference: str) -> dict[str, Any] | None:
    found = await call("GET", "/refund", params={"reference": reference})
    return next((r for r in (found if isinstance(found, list) else []) if str(r.get("reference", "")).lower() == reference.lower()), None)


async def forget_card(token: str) -> None:
    try:
        await call("POST", "/customer/authorization/deactivate", {"authorization_code": token})
    except Refused as e:
        if e.status in (401, 403):
            raise Unsure(str(e)) from e  # our key is wrong, so the card is still known there


def check(headers: Any, body: bytes) -> None:
    """The signature on a message: `t=<seconds>,v1=<key id>:<hex>`, HMAC-SHA512 over `<seconds>.<body>`. There can be several v1 while a secret is replaced."""
    parts = [p.strip().split("=", 1) for p in headers.get("paystack-signature", "").split(",") if "=" in p]
    stamp = next((v for k, v in parts if k == "t"), "")
    want = hmac.new(settings().paystack_webhook_secret.encode(), f"{stamp}.".encode() + body, hashlib.sha512).hexdigest().encode()
    fresh = stamp.isascii() and stamp.isdecimal() and abs(time.time() - int(stamp)) <= 300
    if not fresh or not any(k == "v1" and hmac.compare_digest(want, v.rsplit(":", 1)[-1].encode()) for k, v in parts):
        raise ApiError(401, "bad_signature", "The signature is not valid.")

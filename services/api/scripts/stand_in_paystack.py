"""Plays Paystack on your own computer, so paying can be tried from start to finish. No money moves and nothing leaves the computer.

    uv run uvicorn scripts.stand_in_paystack:app --port 8020

Give the backend PAYSTACK_URL=http://localhost:8020, PAYSTACK_SECRET_KEY=sk_test_stand_in and PAYSTACK_WEBHOOK_SECRET=whsec_stand_in.
It forgets everything when it stops. The real backend refuses to use it on a live system (app/config.py)."""
import hashlib
import hmac
import json
import os
import time
from datetime import UTC, datetime
from html import escape
from typing import Any
from uuid import uuid4

import httpx
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
SECRET, HOOK, SELF = os.environ.get("PAYSTACK_WEBHOOK_SECRET", "whsec_stand_in"), os.environ.get("STAND_IN_WEBHOOK", "http://localhost:8000/webhooks/paystack"), os.environ.get("PAYSTACK_URL", "http://localhost:8020")
payments: dict[str, dict[str, Any]] = {}
refunds: dict[str, dict[str, Any]] = {}
gone: set[str] = set()  # cards we were told to forget
OUTCOMES = {"card": "Pay with a test card", "weak": "Pay with a card whose renewals are refused", "eft": "Pay from a test bank account", "no": "Let the bank say no"}


def signed(body: bytes, secret: str = SECRET, at: float | None = None) -> dict[str, str]:
    t = str(int(at or time.time()))
    return {"content-type": "application/json", "paystack-signature": f"t={t},v1=whk_standin:{hmac.new(secret.encode(), f'{t}.'.encode() + body, hashlib.sha512).hexdigest()}"}


async def tell(event: str, data: dict[str, Any]) -> None:
    body = json.dumps({"event": event, "data": data}).encode()
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            await c.post(HOOK, content=body, headers=signed(body))
    except httpx.HTTPError:
        pass  # like a lost message: the backend finds out by asking


def ok(data: Any, message: str = "Done") -> dict[str, Any]:
    return {"status": True, "message": message, "data": data}


def no(status: int, message: str) -> JSONResponse:
    return JSONResponse({"status": False, "message": message}, status)


def finish(p: dict[str, Any], how: str) -> None:
    good = how != "no"
    p.update(status="success" if good else "failed", gateway_response="Approved" if good else "Insufficient funds", channel="eft" if how == "eft" else "card", paid_at=datetime.now(UTC).isoformat() if good else None, fees=round(p["amount"] * (.02 if how == "eft" else .029) * 1.15) + (0 if how == "eft" else 115) if good else None)
    if good:
        kind = "weak" if how == "weak" else "good"
        p["authorization"] = {"authorization_code": f"AUTH_{kind}_{uuid4().hex[:8]}", "channel": p["channel"], "card_type": "visa ", "brand": "visa", "bank": "TEST BANK", "last4": "0408" if kind == "weak" else "4081", "exp_month": "12", "exp_year": "2030", "country_code": "ZA", "reusable": how != "eft", "signature": f"SIG_{kind}"}


@app.post("/transaction/initialize")
async def initialize(request: Request):
    b = await request.json()
    if b["reference"] in payments:
        return no(400, "Duplicate Transaction Reference")
    code = uuid4().hex[:12]
    payments[b["reference"]] = {"id": len(payments) + 1, "domain": "test", "status": "abandoned", "reference": b["reference"], "amount": int(b["amount"]), "currency": b["currency"], "gateway_response": "The transaction was not completed", "channel": "card", "paid_at": None, "fees": None, "authorization": {}, "customer": {"email": b["email"]},
                                "_back": b["callback_url"], "_cancel": json.loads(b["metadata"])["cancel_action"], "_code": code, "_channels": b["channels"]}
    return ok({"authorization_url": f"{SELF}/pay/{code}", "access_code": code, "reference": b["reference"]})


@app.get("/transaction/verify/{reference}")
async def verify(reference: str):
    p = payments.get(reference)
    return ok({k: v for k, v in p.items() if not k.startswith("_")}) if p else no(400, "Transaction reference not found.")


@app.post("/transaction/charge_authorization")
async def charge(request: Request):
    b = await request.json()
    if b["reference"] in payments:
        return no(400, "Duplicate Transaction Reference")
    if b["authorization_code"] in gone:
        return no(400, "Authorization code is not active")
    p = payments[b["reference"]] = {"id": len(payments) + 1, "domain": "test", "reference": b["reference"], "amount": int(b["amount"]), "currency": b["currency"], "authorization": {}, "customer": {"email": b["email"]}}
    finish(p, "no" if "weak" in b["authorization_code"] else "card")
    return ok(p, "Charge attempted")


@app.post("/refund")
async def refund(request: Request):
    b = await request.json()
    p = payments.get(b["transaction"])
    if b["reference"] in refunds:
        return no(409, f"A refund with reference {b['reference']} already exists")
    if not p or p["status"] != "success" or sum(r["amount"] for r in refunds.values() if r["_of"] == b["transaction"]) + b["amount"] > p["amount"]:
        return no(400, "Refund amount cannot be more than the transaction")
    r = refunds[b["reference"]] = {"id": len(refunds) + 1, "reference": b["reference"], "amount": b["amount"], "currency": "ZAR", "status": "pending", "_of": b["transaction"]}
    return ok(r, "Refund has been queued for processing")


@app.get("/refund")
async def find_refund(reference: str):
    r = refunds.get(reference)
    if r and r["status"] == "pending":
        r["status"] = "processed"
    return ok([r] if r else [])


@app.post("/customer/authorization/deactivate")
async def forget(request: Request):
    gone.add((await request.json())["authorization_code"])
    return ok(None, "Authorization has been deactivated")


@app.get("/pay/{code}")
async def page(code: str):
    p = next((x for x in payments.values() if x.get("_code") == code), None)
    if not p:
        return HTMLResponse("This payment does not exist.", 404)
    ways = "".join(f'<button name="how" value="{k}">{v}</button>' for k, v in OUTCOMES.items() if k != "eft" or "eft" in p["_channels"])
    return HTMLResponse(f"""<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Test payment</title><style>body{{font:18px system-ui;max-width:26rem;margin:3rem auto;padding:0 1rem}}button,a{{display:block;width:100%;box-sizing:border-box;margin:.6rem 0;padding:.9rem;font:inherit;text-align:center}}</style>
        <h1>Test payment</h1><p>This page stands in for Paystack. No money moves.</p><p><strong>R{p['amount'] / 100:,.2f}</strong> for {escape(p['customer']['email'])}</p><form method="post">{ways}</form><a href="{escape(p['_cancel'])}">Go back without paying</a></html>""")


@app.post("/pay/{code}")
async def paid(code: str, how: str = Form()):
    p = next(x for x in payments.values() if x.get("_code") == code)
    if p["status"] != "success":
        finish(p, how)
        if p["status"] == "success":
            await tell("charge.success", {k: v for k, v in p.items() if not k.startswith("_")})
    return RedirectResponse(f"{p['_back']}?trxref={p['reference']}&reference={p['reference']}", 303)

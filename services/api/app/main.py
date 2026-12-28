"""The Afrivexis API."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import ratelimit
from .config import settings
from .context import ADMIN_ONLY, STAFF_PATHS, client_ip, new_request_id
from .db import close_pool, open_pool, transaction
from .errors import ApiError
from .routers import (
    admin,
    assistant,
    bids,
    campaigns,
    companies,
    content,
    credit,
    extractives,
    farming,
    feed,
    gaps,
    growth,
    impact,
    insights,
    integrations,
    investment,
    invoices,
    languages,
    match_desk,
    matches,
    me,
    merchants,
    meta,
    minerals,
    needs,
    network,
    opportunities,
    orgs,
    payments,
    procurement,
    products,
    projects,
    publishers,
    push,
    readiness,
    research_desk,
    results,
    safety,
    sales,
    sectors,
    showcases,
    site,
    source_register,
    stories,
    supply,
    support,
    team,
    trade,
    transport,
    whatsapp,
    workforce,
)

log = logging.getLogger("afrivexis.api")
MAX_BODY = 12 * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if settings().sentry_dsn:
        import sentry_sdk
        sentry_sdk.init(settings().sentry_dsn, environment=settings().environment, send_default_pii=False, max_request_body_size="never")
    await open_pool()
    yield
    await close_pool()


app = FastAPI(title="Afrivexis API", version="1.0.0", description="Connecting Africa to Opportunity.", lifespan=lifespan, docs_url=None if settings().is_live else "/api/docs", redoc_url=None, openapi_url=None if settings().is_live else "/api/v1/openapi.json")


async def _limit(request: Request) -> None:
    """Phone networks put thousands of people behind one address, so that limit is wide and each signed-in session has its own."""
    s = settings()
    if s.web_server_key and hmac.compare_digest(request.headers.get("x-web-server-key", ""), s.web_server_key):
        return  # our own website, asking for public pages it keeps for a minute
    await ratelimit.hit("address", client_ip(request), s.requests_per_address, 60)
    if token := request.headers.get("authorization"):
        await ratelimit.hit("session", hashlib.sha256(token.encode()).hexdigest()[:32], s.requests_per_session, 60)


def _wrong_address(request: Request) -> bool:
    """A browser always says which website a request comes from. A fault in the public site can then never use the staff tools of someone who is signed in there."""
    origin, own = request.headers.get("origin"), settings().admin_url.rstrip("/")
    return bool(own and origin and origin != own and request.url.path.startswith(STAFF_PATHS))


def _error(request: Request, status: int, code: str, message: str, fields: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "fields": fields, "request_id": getattr(request.state, "request_id", None)}}, status)


@app.exception_handler(ApiError)
async def api_error(request: Request, e: ApiError) -> JSONResponse:
    return _error(request, e.status, e.code, e.message, e.fields)


@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, e: RequestValidationError) -> JSONResponse:
    fields = {".".join(str(p) for p in err["loc"][1:]) or "body": err["msg"].removeprefix("Value error, ") for err in e.errors()}
    return _error(request, 422, "invalid", "Please check the highlighted fields.", fields)


@app.exception_handler(HTTPException)
async def http_error(request: Request, e: HTTPException) -> JSONResponse:
    return _error(request, e.status_code, "not_found" if e.status_code == 404 else "error", "This page was not found." if e.status_code == 404 else str(e.detail))


@app.exception_handler(psycopg.Error)
async def db_error(request: Request, e: psycopg.Error) -> JSONResponse:
    if isinstance(e, psycopg.errors.RaiseException) and "last_owner" in str(e):
        return _error(request, 409, "last_owner", "An organisation must always have an Owner. Appoint another first.")
    if isinstance(e, psycopg.errors.RaiseException) and "admin_account_only" in str(e):
        return _error(request, 409, "admin_account_only", ADMIN_ONLY)
    if isinstance(e, psycopg.errors.UniqueViolation):
        return _error(request, 409, "exists", "This already exists.")
    if isinstance(e, psycopg.errors.InsufficientPrivilege):
        log.warning("refused by the database %s: %s", request.state.request_id, e.diag.message_primary)
        return _error(request, 403, "not_allowed", "Your role does not allow this.")
    if isinstance(e, (psycopg.errors.ForeignKeyViolation, psycopg.errors.CheckViolation, psycopg.errors.DataError)):
        return _error(request, 422, "invalid", "One of the values is not allowed.")
    if isinstance(e, (PoolTimeout, psycopg.errors.QueryCanceled)):
        log.warning("%s %s", "no free connection" if isinstance(e, PoolTimeout) else "too slow", request.state.request_id)
        response = _error(request, 503, "busy", "Afrivexis is very busy right now. Please try again in a moment.")
        response.headers["retry-after"] = "10"
        return response
    log.exception("database error %s", getattr(request.state, "request_id", ""))
    return _error(request, 500, "server_error", "Something went wrong on our side. Please try again.")


@app.exception_handler(Exception)
async def crash(request: Request, _: Exception) -> JSONResponse:
    return _error(request, 500, "server_error", "Something went wrong on our side. Please try again.")


@app.middleware("http")
async def envelope(request: Request, call_next):  # noqa: ANN001, ANN201
    request.state.request_id = new_request_id()
    started = time.monotonic()
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        response = _error(request, 413, "too_large", "This file is too large.")
    elif _wrong_address(request):
        response = _error(request, 403, "wrong_address", "Open the admin panel at its own address.")
    else:
        try:
            if request.url.path.startswith("/api/"):
                await _limit(request)
            response = await call_next(request)
        except ApiError as e:
            response = _error(request, e.status, e.code, e.message)
    h = response.headers
    h["x-request-id"] = request.state.request_id
    h["x-content-type-options"] = "nosniff"
    h["referrer-policy"] = "no-referrer"
    h["x-frame-options"] = "DENY"
    if settings().is_live:
        h["strict-transport-security"] = "max-age=63072000; includeSubDomains"
    if "cache-control" not in h:
        # A visitor's conversation and an invitation are private although nobody is signed in.
        private = request.headers.get("authorization") or request.url.path.startswith(("/api/v1/support/tickets", "/api/v1/staff-invitations", "/api/v1/invitations"))
        shared = request.method == "GET" and response.status_code == 200 and not private
        h["cache-control"] = "public, max-age=30" if shared else "no-store"
    h.add_vary_header("authorization")
    route = request.scope.get("route")
    log.info(json.dumps({"id": request.state.request_id, "method": request.method, "route": getattr(route, "path", "unmatched"), "status": response.status_code, "ms": round((time.monotonic() - started) * 1000)}))
    return response


class BodyLimit:
    """Counts what really arrives, because a sender can leave out or lie about the length."""

    def __init__(self, inner: ASGIApp):
        self.inner = inner

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        seen = 0

        async def counted() -> Message:
            nonlocal seen
            m = await receive()
            seen += len(m.get("body", b""))
            if seen > MAX_BODY:
                raise ApiError(413, "too_large", "This file is too large.")
            return m

        await self.inner(scope, counted if scope["type"] == "http" else receive, send)


app.add_middleware(BodyLimit)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings().cors_origins.split(",") if o.strip()], allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["authorization", "content-type", "idempotency-key", "x-support-key"], expose_headers=["x-request-id", "content-disposition"], max_age=600)


@app.get("/healthz", include_in_schema=False)
async def alive() -> dict[str, bool]:
    return {"ok": True}


@app.get("/readyz", include_in_schema=False)
async def ready() -> dict[str, bool]:
    async with transaction() as db:
        await db.val("select 1 from country_config limit 1")
    return {"ok": True}


v1 = APIRouter(prefix="/api/v1")
for r in (insights.desk, insights.router, meta.router, site.router, me.router, orgs.router, merchants.router, stories.router, opportunities.router, opportunities.report_router, companies.router, companies.staff, products.router, products.desk, trade.router, trade.desk, gaps.router, gaps.desk, transport.router, transport.desk, extractives.router, extractives.desk, farming.router, farming.desk, minerals.router, minerals.desk, credit.router, credit.desk, payments.router, payments.desk, research_desk.router, source_register.router, source_register.desk, network.router, needs.router, supply.router, matches.router, match_desk.router, procurement.router, projects.router, showcases.router, bids.router, impact.router,
          content.router, content.desk, assistant.router, growth.router, investment.router, investment.desk, site.desk, site.legal, workforce.router, team.router, team.join, support.router, support.desk, support.email_desk, admin.router, integrations.router, invoices.router, invoices.desk, sales.router,
          campaigns.router, publishers.router, readiness.router, results.router, safety.router, sectors.router, languages.router, whatsapp.router, push.router, feed.router, feed.desk):
    v1.include_router(r)
app.include_router(v1)
app.include_router(integrations.partner, prefix="/api")
app.include_router(publishers.partner, prefix="/api")
app.include_router(integrations.inbound)
app.include_router(whatsapp.inbound)

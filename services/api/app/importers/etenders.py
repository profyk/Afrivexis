"""South Africa's official tender feed, in the Open Contracting Data Standard.

Feed: https://ocds-api.etenders.gov.za (public, no key). It leaves tender status blank and
publishes cancellation letters as ordinary releases, so both are handled here.

Seen on 22 December 2026: some notices make the service fail, and one of them fails the whole page
it falls on with an empty 500. A failed page is therefore split until only those notices are left out,
and each one is counted as failed so staff know that something is missing.
"""
from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from .http import get

API = "https://ocds-api.etenders.gov.za/api/OCDSReleases"
PAGE = 64  # a power of two, so that a failed page splits evenly
PAUSE = 0.3  # seconds; the service publishes no limit, so stay gentle
UNREADABLE = "The tender service fails when asked for this notice. Look for it on the eTenders website."
PORTAL = "https://www.etenders.gov.za/Home/opportunities?id=1"  # there is no public page per tender
# The feed marks its times "Z" but they are South African times: they gather at 10:00, 11:00 and 12:00,
# the usual closing hours. Read as UTC, every tender would seem to close two hours late.
LOCAL = ZoneInfo("Africa/Johannesburg")
# Buyers also publish news about earlier tenders as if it were a new one. A person looks at these first.
NEWS = re.compile(r"names? of bidders|bidders?['’]? ?list|bids? received|(notice|notification|publication|intention) (of|to) (the )?award|validity (period )?extension|exten(d|sion of) (the )?(tender |bid )?validity", re.I)
CLASSES = {"goods": "goods", "works": "works", "services": "services"}


def _when(v: Any) -> datetime | None:
    if not v or str(v).startswith("0001"):
        return None
    return datetime.fromisoformat(str(v).replace("Z", "+00:00")).replace(tzinfo=LOCAL)


def parse(release: dict[str, Any]) -> dict[str, Any]:
    t = release.get("tender") or {}
    reference, description = (t.get("title") or "").strip(), " ".join((t.get("description") or "").split())
    buyer = (t.get("procuringEntity") or {}).get("name") or (release.get("buyer") or {}).get("name")
    if not release.get("ocid") or not buyer or not (description or reference):
        raise ValueError("The release has no ocid, buyer or description")
    # The feed's "title" is usually the buyer's reference number; the description says what is wanted.
    title = description if len(description) >= 5 else reference
    if len(title) > 180:
        title = title[:177].rsplit(" ", 1)[0] + "…"
    docs = [{"title": d.get("title") or "Tender document", "url": d["url"], "published_at": _when(d.get("datePublished"))} for d in t.get("documents") or [] if str(d.get("url", "")).startswith("http")]
    text = f"{description} {' '.join(d['title'] for d in docs)} {t.get('status') or ''}".lower()
    amount = (t.get("value") or {}).get("amount") or None  # 0 means "not stated" in this feed
    period = t.get("tenderPeriod") or {}
    published = _when(release.get("date"))
    return {
        "external_id": release["ocid"], "category": "procurement", "type": t.get("procurementMethodDetails") or "Tender",
        "title": title, "description": description, "buyer_name": buyer.strip(), "country_code": "ZA",
        "procurement_class": CLASSES.get((t.get("mainProcurementCategory") or "").lower()),
        "published_on": (_when(period.get("startDate")) or published or datetime.now(LOCAL)).date(), "closes_at": _when(period.get("endDate")),
        "value_min": amount, "value_max": amount, "currency": (t.get("value") or {}).get("currency") if amount else None,
        "eligibility": t.get("eligibilityCriteria") or None, "submission_method": t.get("submissionMethodDetails") or None,
        "source_url": PORTAL, "record_url": f"{API}/release/{release['ocid']}", "source_reference": reference or None, "source_published_at": published,
        "documents": docs, "cancelled": "cancel" in text, "news": bool(NEWS.search(f"{reference} {text}")), "raw": release,
    }


async def read(client: httpx.AsyncClient, params: dict[str, Any], page: int, size: int = PAGE) -> list[dict[str, Any] | None]:
    """One page of releases. None stands for a notice that the service can't return."""
    await asyncio.sleep(PAUSE)
    r = await get(client, API, {**params, "PageNumber": page, "PageSize": size})
    if r.status_code != 500:
        r.raise_for_status()
        return r.json().get("releases") or []
    if size == 1:
        return [None]
    first = await read(client, params, 2 * page - 1, size // 2)
    return first if len(first) < size // 2 else first + await read(client, params, 2 * page, size // 2)


async def fetch(since: datetime | None) -> AsyncIterator[dict[str, Any]]:
    # A week of overlap picks up notices that the service could not return at first.
    start = (since.date() - timedelta(days=7)) if since else date.today() - timedelta(days=30)
    params = {"dateFrom": start.isoformat(), "dateTo": date.today().isoformat()}
    async with httpx.AsyncClient(timeout=90, headers={"user-agent": "tender-importer/1.0", "accept": "application/json"}) as client:
        for page in range(1, 401):
            releases = await read(client, params, page)
            if len(releases) == PAGE and not any(releases):
                raise RuntimeError("The tender service is failing for every notice")
            for rel in releases:
                if rel is None:
                    yield {"external_id": None, "raw": None, "error": UNREADABLE}
                    continue
                try:
                    yield parse(rel)
                except (ValueError, KeyError, TypeError) as e:
                    yield {"external_id": rel.get("ocid"), "raw": rel, "error": str(e)}
            if len(releases) < PAGE:
                return

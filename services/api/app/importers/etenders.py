"""South Africa's official tender feed, in the Open Contracting Data Standard.

Feed: https://ocds-api.etenders.gov.za (public, no key). It leaves tender status blank and
publishes cancellation letters as ordinary releases, so both are handled here.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx

API = "https://ocds-api.etenders.gov.za/api/OCDSReleases"
PAGE = 100
CLASSES = {"goods": "goods", "works": "works", "services": "services"}


def _when(v: Any) -> datetime | None:
    if not v or str(v).startswith("0001"):
        return None
    d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=UTC)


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
        "published_on": (_when(period.get("startDate")) or published or datetime.now(UTC)).date(), "closes_at": _when(period.get("endDate")),
        "value_min": amount, "value_max": amount, "currency": (t.get("value") or {}).get("currency") if amount else None,
        "eligibility": t.get("eligibilityCriteria") or None, "submission_method": t.get("submissionMethodDetails") or None,
        "source_url": f"{API}/release/{release['ocid']}", "source_reference": reference or None, "source_published_at": published,
        "documents": docs, "cancelled": "cancel" in text, "raw": release,
    }


async def fetch(since: datetime | None) -> AsyncIterator[dict[str, Any]]:
    start = (since.date() - timedelta(days=2)) if since else date.today() - timedelta(days=30)
    params: dict[str, Any] = {"PageSize": PAGE, "dateFrom": start.isoformat(), "dateTo": date.today().isoformat()}
    async with httpx.AsyncClient(timeout=90, headers={"user-agent": "Afrivexis importer", "accept": "application/json"}) as client:
        for page in range(1, 201):
            for attempt in range(4):
                try:
                    r = await client.get(API, params={**params, "PageNumber": page})
                    r.raise_for_status()
                    break
                except httpx.HTTPError:
                    if attempt == 3:
                        raise
                    await asyncio.sleep(5 * 3**attempt)
            releases = r.json().get("releases") or []
            for rel in releases:
                try:
                    yield parse(rel)
                except (ValueError, KeyError, TypeError) as e:
                    yield {"external_id": rel.get("ocid"), "raw": rel, "error": str(e)}
            if len(releases) < PAGE:
                return
            await asyncio.sleep(1)  # no published limit, so stay gentle

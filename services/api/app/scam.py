"""Looks for common signs of a scam. A hit is a caution to the reader, never a finding about the sender."""
from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from .db import Db

PAY = r"(?:pay|paid|payment|deposit|transfer|send|fee|fees|e-?wallet|cash ?send|instant money|voucher)"
PRIZE = r"(?:tender|contract|award|appointment|bid|funding|grant|loan|job|purchase order|vendor number|supplier number)"
SIGNS: list[tuple[str, re.Pattern[str], str]] = [
    ("upfront_fee", re.compile(rf"\b(?:{PAY}\b[^.!?\n]{{0,60}}\b(?:to|before|for|release|secure|unlock|receive|get)\b[^.!?\n]{{0,40}}\b{PRIZE}|{PRIZE}\b[^.!?\n]{{0,60}}\b(?:release|admin(?:istration)?|registration|processing|facilitation|unlock)\s+fee"
        r"|\b(?:pay|send|deposit|transfer)\b[^.!?\n]{0,40}\b(?:registration|admin(?:istration)?|processing|release|joining|clearance|facilitation|refundable|activation)\s+(?:fee|deposit|payment))", re.I),
     "This asks for money before a tender, job or funding. Government buyers do not charge a fee to award a tender."),
    ("guaranteed", re.compile(rf"\bguarantee[ds]?\b[^.!?\n]{{0,40}}\b{PRIZE}|\b{PRIZE}\b[^.!?\n]{{0,30}}\bguaranteed\b", re.I), "Nobody can guarantee a tender, job or funding."),
    ("influence", re.compile(r"\b(?:inside contact|know someone (?:in|at)|influence the|bribe|facilitation fee|kick ?back)\b", re.I), "This suggests influencing a decision. That is a crime. Report it."),
    ("secrets", re.compile(r"\b(?:send|share|give|confirm|provide)\b[^.!?\n]{0,40}\b(?:otp|one[- ]time pin|password|card number|cvv|banking pin|login details)\b", re.I), "Never share a password, one-time PIN or card number. Afrivexis will not ask for them."),
    ("hard_to_trace", re.compile(rf"\b{PAY}\b[^.!?\n]{{0,40}}\b(?:bitcoin|crypto|usdt|gift ?cards?)\b", re.I), "Crypto and gift card payments are hard to get back."),
]
DENIED = re.compile(r"\b(?:never|not|no|don[’']t|without|free of)\b[^.!?\n]{0,30}$", re.I)
SAFE_STEPS = ["Check the listing on the buyer’s own website or the official tender portal.", "Call the buyer on a number from its official website, not from the message.", "Do not pay to be considered for a tender, job or grant.", "Report it to us, and to the police if you lost money."]


def signs(*texts: str | None) -> list[dict[str, str]]:
    text = "\n".join(t for t in texts if t)
    out = []
    for code, pattern, advice in SIGNS:
        m = pattern.search(text)
        # "We never charge a fee to award a tender" is a warning, not a scam.
        if m and not DENIED.search(text[max(0, m.start() - 40):m.start()]):
            out.append({"code": code, "advice": advice})
    return out


async def warnings(db: Db, *texts: str | None) -> list[dict[str, str]]:
    found = signs(*texts)
    return found if found and await db.val("select enabled from feature_flags where key = 'scam_checks'") else []


async def note(db: Db, kind: str, target: UUID, texts: list[str | None], org: UUID | None = None, user: UUID | None = None) -> None:
    """Keeps only that a sign was seen, so staff can spot a pattern without reading private messages."""
    for s in await warnings(db, *texts):
        async with db.system():
            await db.run("insert into safety_signals (organisation_id, user_id, target_type, target_id, code) values (%(o)s, %(u)s, %(k)s, %(t)s, %(c)s) on conflict do nothing", o=org, u=user, k=kind, t=target, c=s["code"])


async def caution(db: Db, org: UUID) -> dict[str, Any] | None:
    async with db.system():
        return await db.one("select caution_note as note, caution_at as since from organisations where id = %(o)s and caution_note is not null", o=org)

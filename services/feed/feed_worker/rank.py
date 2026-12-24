"""Puts posts in the best order for one person. No database here, so every rule can be read and tested by itself.

Each reason gives points, and the weights in the admin panel say how many at most. Nothing about payment is known here, so nobody can pay for a place."""
from __future__ import annotations

import hashlib
import math
from collections import Counter, deque
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, NamedTuple
from uuid import UUID

WEIGHTS: dict[str, float] = {"topic": 35, "follow": 30, "fresh": 30, "industry": 25, "learned": 25, "country": 20, "crowd": 15, "region": 12, "closing": 12, "variety": 12, "explore": 6}
LIST = 240           # posts in one list. After them the backend goes on with the newest
HALF_FRESH = 72      # hours in which a post loses half of its points for being new
LESSON_FRESH = .3    # lessons do not age
REACH = .7           # a post from abroad that also counts for this country
A_MERCHANT, NEAR_BY = 2, 20  # at most two posts of one merchant in any twenty
LOOK_BACK = 5        # the same kind among the last five posts costs points
SEEN, SEEN_MOST, READ = 6, 5, 15     # points off for each time it was in the feed, and when it was opened
LEAN = .4            # what someone called themselves when joining says less than a topic they chose
TASTE = {"t": 1.0, "s": 1.0, "o": 1.0, "k": .5, "w": .5}
CROWD_FROM = 5

# "I am ..." when joining, in the names of our topics.
LABELS: dict[str, tuple[str, ...]] = {"entrepreneur": ("start", "funding"), "youth_entrepreneur": ("start", "funding", "youth"), "student": ("training", "career"), "professional": ("jobs", "career"), "job_seeker": ("jobs", "training"), "artisan": ("jobs", "training"), "informal_business": ("start", "rural"),
          "sme": ("growth", "tenders"), "supplier": ("tenders", "buyers"), "buyer": ("offers",), "farmer": ("buyers", "rural"), "exporter": ("export", "buyers"), "investor": ("investors", "news"), "mentor": ("events", "youth"), "researcher": ("news",), "ngo": ("funding", "events"), "government": ("news", "tenders")}


class Post(NamedTuple):
    kind: str
    id: UUID
    grp: str
    at: datetime
    until: datetime | None = None
    org: UUID | None = None
    country: str | None = None
    region: UUID | None = None
    reaches: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    times: int = 0                  # how often it was in this person's feed
    did: tuple[str, ...] = ()       # opened, saved, shared
    crowds: Mapping[str, int] = {}  # crowd -> how many people like this one saved or shared it


class Who(NamedTuple):
    country: str | None = None
    region: UUID | None = None
    topics: frozenset[str] = frozenset()
    industries: Mapping[str, str] = {}       # each industry that counts -> the one the person chose
    labels: tuple[str, ...] = ()
    follows: frozenset[UUID] = frozenset()
    tastes: Mapping[str, float] = {}         # already faded to today


class Pick(NamedTuple):
    post: Post
    points: float
    parts: list[tuple[str, str, float]]  # reason, name, points


def weights(*rows: Mapping[str, Any] | None) -> dict[str, float]:
    """The general weights, then those of the country, then those of the region."""
    out = dict(WEIGHTS)
    for row in rows:
        out |= {k: float(v) for k, v in (row or {}).items() if k in WEIGHTS}
    return out


def crowds(who: Who) -> list[str]:
    """The groups of people this person is part of. Never health, belief or origin: see `reader.SENSITIVE_INDUSTRIES`."""
    if not who.country:
        return []
    chosen = dict.fromkeys(who.industries.values())
    return [*(f"{who.country}:{who.region}|s:{s}" for s in chosen if who.region), *(f"{who.country}|s:{s}" for s in chosen), *(f"{who.country}|t:{t}" for t in sorted(who.topics))]


def score(p: Post, who: Who, w: Mapping[str, float], now: datetime) -> list[tuple[str, str, float]]:
    """Every reason for and against this post, with its points."""
    out: list[tuple[str, str, float]] = []
    add = out.append
    topics = [t[2:] for t in p.tags if t.startswith("t:")]
    industries = [s[2:] for s in p.tags if s.startswith("s:")]
    if mine := [t for t in topics if t in who.topics]:
        add(("topic", mine[0], w["topic"] * min(1.3, .85 + .15 * len(mine))))
    elif near := [t for t in topics if any(t in LABELS.get(x, ()) for x in who.labels)]:
        add(("label", near[0], w["topic"] * LEAN))
    if fit := next((s for s in industries if s in who.industries), None):
        add(("industry", who.industries[fit], w["industry"]))
    if p.org and p.org in who.follows:
        add(("follow", "", w["follow"]))
    if who.tastes:
        tags = [*p.tags, f"k:{p.grp}", *([f"o:{p.org}"] if p.org else [])]
        felt = {t: who.tastes[t] * TASTE[t[0]] for t in tags if t in who.tastes}
        if felt:
            total = sum(felt.values())
            strongest = max(felt, key=lambda t: (felt[t] if total > 0 else -felt[t], t[0] != "w", t))
            add(("learned", strongest, w["learned"] * math.tanh(total / 6)))
    if who.country:
        if p.country == who.country:
            add(("country", who.country, w["country"]))
        elif who.country in p.reaches:
            add(("reaches", who.country, w["country"] * REACH))
        elif p.country is None and not p.reaches:
            add(("everywhere", "", w["country"] / 2))
        if who.region and p.region == who.region:
            add(("region", str(who.region), w["region"]))
    if p.crowds:
        name = max(p.crowds, key=lambda c: (p.crowds[c], c))
        add(("crowd", name.split("|", 1)[1], w["crowd"] * min(1.0, (1 + math.log2(p.crowds[name] / CROWD_FROM)) / 3)))
    add(("fresh", "", w["fresh"] * (LESSON_FRESH if p.grp == "lessons" else .5 ** (max((now - p.at).total_seconds(), 0) / 3600 / HALF_FRESH))))
    if p.until and (days := (p.until - now).total_seconds() / 86400) <= 14:
        # Two days or less is too late to prepare anything, so the points go down again.
        add(("closing", "", w["closing"] * (1 - days / 16 if days >= 2 else days / 2 * .875)))
    if p.times:
        add(("seen", "", -SEEN * min(p.times, SEEN_MOST)))
    if p.did:
        add(("read", "", -READ))
    return out


def _known_interest(parts: Iterable[tuple[str, str, float]]) -> bool:
    return any(r in ("topic", "industry", "follow", "label") or (r == "learned" and n > 1) for r, _, n in parts)


def order(posts: Iterable[Post], who: Who, w: Mapping[str, float], now: datetime, seed: str = "", most: int = LIST) -> list[Pick]:
    """The best post first, then again the best of what is left, while keeping kinds and merchants mixed. Every so often something different."""
    groups: dict[str, list[Pick]] = {}
    different: dict[bool, list[Pick]] = {True: [], False: []}  # from another country, or from their own
    has_interest = bool(who.topics or who.industries or who.labels or any(v > 1 for v in who.tastes.values()))
    for p in posts:
        parts = score(p, who, w, now)
        pick = Pick(p, sum(x[2] for x in parts), parts)
        groups.setdefault(p.grp, []).append(pick)
        abroad = bool(who.country and p.country and p.country != who.country and who.country not in p.reaches)
        if not p.times and not p.did and (abroad or has_interest) and not _known_interest(parts) and not any(r == "learned" for r, _, n in parts if n < -1):
            different[abroad].append(pick)
    for g in groups.values():
        g.sort(key=lambda x: (-x.points, str(x.post.id)))
    # By chance, but the same all day, and newer posts have the better chance.
    for d in different.values():
        d.sort(key=lambda x: (int(hashlib.sha256(f"{seed}{x.post.id}".encode()).hexdigest()[:8], 16) / 2**32) * (1 + max((now - x.post.at).total_seconds(), 0) / 86400 / 10))
    out: list[Pick] = []
    used: set[tuple[str, UUID]] = set()
    kinds: deque[str] = deque(maxlen=LOOK_BACK)
    orgs: deque[UUID | None] = deque(maxlen=NEAR_BY - 1)
    kinds_of = sorted(groups.items())  # two equal posts always stand in the same order
    every, turn = int(w["explore"]), True

    def free(x: Pick) -> bool:
        return (x.post.kind, x.post.id) not in used and (x.post.org is None or orgs.count(x.post.org) < A_MERCHANT)

    while len(out) < most:
        best: Pick | None = None
        if every and len(out) % every == every - 1:
            best = next((x for x in different[turn] if free(x)), None) or next((x for x in different[not turn] if free(x)), None)
            if best:
                best = best._replace(parts=[("different", "", 0.0), *best.parts])
                turn = not turn
        if best is None:
            near, top = Counter(kinds), -math.inf
            for name, g in kinds_of:
                while g and (g[0].post.kind, g[0].post.id) in used:
                    g.pop(0)
                if (x := next((x for x in g if free(x)), None)) and (n := x.points - w["variety"] * near[name]) > top:
                    best, top = x, n
        if best is None:
            break
        used.add((best.post.kind, best.post.id))
        kinds.append(best.post.grp)
        orgs.append(best.post.org)
        out.append(best)
    return out


TOLD = ("follow", "topic", "industry", "crowd", "learned", "region", "label", "different", "closing", "country", "reaches")


def why(p: Pick, most: int = 3) -> list[list[str]]:
    """The reasons a person can recognise, the strongest first."""
    good = [x for x in p.parts if x[0] in TOLD and (x[2] > 1 or x[0] == "different")]
    good.sort(key=lambda x: (x[0] != "different", -x[2]))
    return [[r, n] for r, n, _ in good[:most]]

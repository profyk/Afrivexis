"""Decides whether a business can give what another one needs, and says why. No database here, so every rule is easy to test.

The points are 40 for the thing itself, 20 for reaching the country (5 when nobody said), 15 for the industry, 15 for amount and price, 5 for the date and 5 for the goals.
Payment, sponsoring and the level of checks are not here on purpose: they never change a match."""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from datetime import date, timedelta
from typing import Any, NamedTuple

VERSION = 1
CLOSE, LOOK = 65, 45
# into one measure: weight in kg, volume in litres
UNITS: dict[str, tuple[str, float]] = {"kg": ("kg", 1), "kgs": ("kg", 1), "kilogram": ("kg", 1), "kilograms": ("kg", 1), "tonne": ("kg", 1000), "tonnes": ("kg", 1000), "ton": ("kg", 1000), "tons": ("kg", 1000), "t": ("kg", 1000),
    "litre": ("l", 1), "litres": ("l", 1), "liter": ("l", 1), "liters": ("l", 1), "l": ("l", 1), "each": ("each", 1), "unit": ("each", 1), "units": ("each", 1), "piece": ("each", 1), "pieces": ("each", 1), "head": ("each", 1), "dozen": ("each", 12),
    "m": ("m", 1), "metre": ("m", 1), "metres": ("m", 1), "m2": ("m2", 1), "m3": ("m3", 1), "hour": ("hour", 1), "hours": ("hour", 1), "day": ("day", 1), "days": ("day", 1), "month": ("month", 1), "months": ("month", 1)}
AMOUNT = re.compile(r"(\d[\d ,]*(?:\.\d+)?)\s*([a-z]+[23]?)\b", re.I)


class Need(NamedTuple):
    kind: str
    organisation: Any
    country: str
    from_country: str | None
    names: Collection[str]
    terms: Collection[str]
    head: str | None
    sectors: Collection[str]
    facts: Mapping[str, Any]


class Offer(NamedTuple):
    kind: str
    organisation: Any
    country: str
    names: Collection[str]
    terms: Collection[str]
    head: str | None
    sectors: Collection[str]
    reach: Collection[str]
    anywhere: bool        # the business didn't say where it delivers
    facts: Mapping[str, Any]


class Around(NamedTuple):
    """What we know about industries and goals."""
    parents: Mapping[str, str | None]
    links: Collection[tuple[str, str]]                      # an industry and one that it needs
    goals: Mapping[Any, Mapping[str, Collection[str]]]      # organisation -> goal -> countries


class Result(NamedTuple):
    points: int
    closeness: str
    reasons: list[dict[str, Any]]
    near: str             # country, africa or abroad. It decides the order, never the points


def measure(amount: float | None, unit: str | None) -> tuple[str, float] | None:
    u = UNITS.get((unit or "").lower())
    return (u[0], float(amount) * u[1]) if amount and u else None


def in_words(text: str | None) -> tuple[str, float] | None:
    """The first amount that a person wrote, such as "10 tonnes" or "from 500 kg"."""
    for m in AMOUNT.finditer(text or ""):
        number = re.sub(r"[ ,]", "", m[1])
        if found := measure(float(number), m[2]):
            return found
    return None


def reason(what: str, fits: str, text: str, label: str, side: str = "both") -> dict[str, Any]:
    """`fits` is yes, partly or unknown. `label` says how sure it is. A reason for the buyer only never reaches the seller."""
    return {"what": what, "fits": fits, "text": text, "label": label, "side": side}


def thing(n: Need, o: Offer) -> float:
    """How much of the thing itself is the same, from 0 to 1. A cattle feed must not meet a need for cattle, so the main word counts most."""
    if not n.names:
        return 0
    names, terms = set(o.names), set(o.terms)
    share = sum(1.0 if w in names else .6 if w in terms else 0 for w in n.names) / len(n.names)
    if n.head not in names and n.head not in terms:
        return 0
    if o.head != n.head and o.head not in n.names:
        share *= .6
    return share


def _amount(n: Need, o: Offer, out: list[dict[str, Any]]) -> int:
    points, want = 0, measure(n.facts.get("amount"), n.facts.get("unit"))
    least, has = in_words(o.facts.get("minimum_order")), measure(o.facts.get("quantity"), o.facts.get("unit"))
    if want and least and least[0] == want[0]:
        if want[1] >= least[1]:
            points += 8
            out.append(reason("amount", "yes", f"The amount is above the minimum order of {o.facts['minimum_order']}.", "said"))
        else:
            out.append(reason("amount", "partly", f"The minimum order is {o.facts['minimum_order']}, which is more than needed. Ask for a smaller first order.", "said"))
    elif want and has and has[0] == want[0]:
        enough = has[1] >= want[1]
        points += 8 if enough else 4
        out.append(reason("amount", "yes" if enough else "partly", "The amount on offer covers the need." if enough else "The amount on offer covers a part of the need.", "said"))
    else:
        out.append(reason("amount", "unknown", "Ask whether the amount is possible.", "unknown"))
    # A total can be compared only when we know the price for one unit of the same kind.
    price, per = o.facts.get("price_from"), in_words(f"1 {str(o.facts.get('price_unit') or '').lower().removeprefix('per ').strip()}")
    budget = n.facts.get("budget")
    if budget and price and want and per and per[0] == want[0] and o.facts.get("currency") == n.facts.get("currency"):
        total = float(price) * want[1] / per[1]
        fits = total <= float(budget)
        points += 7 if fits else 0
        out.append(reason("price", "yes" if fits else "partly", "The starting price fits your budget." if fits else "The starting price is above your budget.", "estimate", "buyer"))
    return points


def compare(n: Need, o: Offer, around: Around, today: date) -> Result | None:
    """The result, or nothing when they don't fit. What we don't know is never a no: the reasons tell what to ask."""
    if n.organisation == o.organisation or (n.kind == "transport") != (o.kind == "transport"):
        return None
    if n.kind == "service" and o.kind != "service" or n.kind == "product" and o.kind not in ("product", "produce"):
        return None
    near = "abroad" if o.facts.get("international") else "country" if o.country == n.country else "africa"
    look = n.facts.get("look") or "abroad"
    if n.kind != "transport" and (look == "country" and near != "country" or look == "africa" and near == "abroad"):
        return None  # the buyer said how far to look
    out: list[dict[str, Any]] = []
    points = 0
    if o.kind == "transport":
        there, back = o.facts.get("from_country"), o.facts.get("to_country")
        if (n.from_country, n.country) != (there, back) and not (o.facts.get("both_ways") and (n.from_country, n.country) == (back, there)):
            return None
        points += 60
        out.append(reason("item", "yes", "The route is the one you need.", "said"))
        sure = True
    else:
        share = thing(n, o)
        if share <= .5:
            return None
        points += round(40 * share)
        out.append(reason("item", "yes" if share >= .8 else "partly", f"Offers {o.facts['name']}.", "said"))
        sure = n.country == o.country or n.country in o.reach
        if sure:
            points += 20
            out.append(reason("reach", "yes", "Both are in the same country." if n.country == o.country else "Delivers to the country where it is needed.", "said"))
        elif not o.anywhere:
            return None  # the business said where it delivers, and this country is not there
        elif n.country in (o.facts.get("markets") or ()):
            points += 14
            out.append(reason("reach", "partly", "Works in this country. Ask about delivery.", "said"))
        else:
            points += 5  # exactly the right thing is worth a look, also when a seller forgot to say where it delivers
            out.append(reason("reach", "unknown", "Ask whether they deliver to this country.", "unknown"))
    if not n.sectors or not o.sectors:
        out.append(reason("industry", "unknown", "The industry is not filled in.", "unknown"))
    elif set(n.sectors) & set(o.sectors):
        points += 15
        out.append(reason("industry", "yes", "The industry is the same.", "said"))
    else:
        up = lambda codes: {around.parents.get(c) or c for c in codes}  # noqa: E731
        near = up(n.sectors) & up(o.sectors)
        if near or any((a, b) in around.links for a in up(n.sectors) for b in up(o.sectors)):
            points += 10 if near else 6
            out.append(reason("industry", "partly", "The industries work together.", "estimate"))
    points += _amount(n, o, out)
    lead, by = o.facts.get("lead_time_days"), n.facts.get("needed_by")
    if by:
        by = date.fromisoformat(by)
        if lead is None:
            out.append(reason("date", "unknown", "Ask whether they can deliver in time.", "unknown"))
        elif today + timedelta(days=lead) <= by:
            points += 5
            out.append(reason("date", "yes", f"Can deliver in {lead} {'day' if lead == 1 else 'days'}, which is in time.", "said"))
        else:
            out.append(reason("date", "partly", f"Delivery takes {lead} days, which may be too late.", "said"))
    sells, buys = around.goals.get(o.organisation, {}), around.goals.get(n.organisation, {})
    wants = [c for g in ("find_buyers", "export") if g in sells for c in (sells[g] or (n.country,))]
    looks = [c for g in ("find_suppliers", "import", "find_transport") if g in buys for c in (buys[g] or (o.country,))]
    if n.country in wants or o.country in looks:
        points += 5
        out.append(reason("goal", "yes", "Fits what the business wants to achieve here.", "said"))
    points = min(points, 100)
    if points < LOOK:
        return None
    return Result(points, "close" if points >= CLOSE and sure else "look", out, near)

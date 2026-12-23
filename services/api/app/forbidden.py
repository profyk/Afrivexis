"""Things nobody may offer or ask for on Afrivexis, and things that have their own page with checked papers.
The rules are narrow on purpose: a goldsmith, a diamond drill bit and a diesel generator must pass. A person still looks at what the words can't catch."""
import re
from typing import NamedTuple

from .errors import invalid
from .scam import DENIED


class Rule(NamedTuple):
    code: str
    pattern: re.Pattern[str]
    message: str


GEMS = r"(?:rough|raw|uncut|unpolished|alluvial)"
METAL = r"(?:gold|platinum|palladium|rhodium|iridium|ruthenium)"
RULES: list[Rule] = [
    Rule("precious_metal", re.compile(rf"\b(?:{GEMS}|unrefined|unwrought|dor[eé]) {METAL}\b|\b{METAL}[ -](?:dor[eé]|bars?|bullion|nuggets?|dust|powder|concentrates?|ore|matte|sponge|ingots?|grain)\b(?!\s+(?:mould|scale|tester|testing|polish|display))|\bdor[eé] bars?\b", re.I),
         "Nobody may offer or ask for gold or platinum on Afrivexis, because so many of these offers are false and the law allows only licensed people to trade it."),
    Rule("rough_diamond", re.compile(rf"\b{GEMS}\s+(?:\w+\s+)?diamonds?\b(?!-)|\bdiamonds? in the rough\b", re.I),
         "Nobody may offer or ask for rough diamonds on Afrivexis. Only licensed people may trade them, through the official exchange."),
    Rule("explosives", re.compile(r"\b(?:dynamite|gelignite|anfo|detonators?|blasting caps?|detonating cord|shock tubes?|emulsion explosives?|explosives? (?:for sale|supply|supplier|products?|in stock|available))\b|\b(?:sell|selling|supply|supplying|buy|supply of|sale of|purchase of)\s+(?:\w+\s+)?explosives\b", re.I),
         "Explosives can't be offered or asked for here. A blasting company may offer its service under Mining, oil and gas."),
    Rule("mining_rights", re.compile(r"\b(?:mining|prospecting)\s+(?:rights?|permits?|licen[cs]es?)\s+(?:\w+\s+)?(?:for sale|to let|to rent|available)\b|\b(?:sell|selling|sale of|buy|lease|leasing|rent out)\s+(?:(?:a|an|our|my|the|your)\s+)?(?:\w+\s+)?(?:mining|prospecting)\s+(?:rights?|permits?|licen[cs]es?)\b", re.I),
         "Mining rights and permits can't be offered here. A permit may not be passed on at all, and a right only with the Minister’s written consent."),
    Rule("fuel_allocation", re.compile(r"\bjp-?54\b|\b(?:fuel|diesel|crude|oil|petroleum)\s+(?:oil\s+)?allocations?\b|\ballocation\s+(?:holder|of\s+(?:crude|diesel|fuel|jet))\b|\b(?:en ?590|jet a-?1|d6|mazut|crude)\b[^.!?\n]{0,60}\b(?:tank ?farm|rotterdam|houston|fujairah|tank[- ]to[- ]tank|dip ?and ?pay|ncnda|imfpa|mandate)\b", re.I),
         "Fuel “allocations” and fuel in foreign tank farms are among the most common frauds, so they can't be offered or asked for here."),
    Rule("uranium", re.compile(r"\b(?:uranium|yellow ?cake|thorium|plutonium|red mercury|osmium[- ]187)\b(?!\s+(?:testing|analysis|monitoring|free))", re.I), "Radioactive material can't be offered or asked for on Afrivexis."),
]
# These have a home where the seller's licence is checked first, so they may not slip in as an ordinary product.
FUEL = r"(?:diesel|petrol|paraffin|illuminating paraffin|kerosene|gasoline|lp ?gas|lpg|unleaded|ulp ?9[35])"
ORE = r"(?:coal|chrome|chromite|manganese|iron ore|vanadium|fluorspar|phosphate rock|bauxite|lithium|copper ore|tantalite|coltan|anthracite)"
LICENSED = re.compile(rf"^\s*(?:(?:bulk|wholesale|automotive|clean|cheap|affordable|low[- ]sulphur|\d+\s*ppm|\d+\s*litres? of|supply of|supplier of)\s+)*{FUEL}(?:\s+(?:fuel|gas|\d+\s*ppm|\d+|supply|supplies|sales?|deliver(?:y|ies|ed)|wholesale|in bulk|for sale|per litre|cylinders?|refills?|bulk|and|{FUEL}))*\s*$"
    rf"|\b{ORE}\s+(?:ore|concentrates?|fines|lumpy|lumps?|for sale|in bulk|rb ?[123]|duff|peas|nuts|rom|supply)\b|^\s*(?:(?:bulk|raw|washed|steam|thermal|coking|export)\s+)*{ORE}\s*$", re.I)
ELSEWHERE = "Fuel, gas and minerals are offered under Mining, oil and gas in your portal, where we check the licence first."


def found(*texts: str | None, leave_out: frozenset[str] = frozenset()) -> Rule | None:
    text = "\n".join(t for t in texts if t)
    for rule in (r for r in RULES if r.code not in leave_out):
        for m in rule.pattern.finditer(text):
            # "We do not sell explosives" is fine.
            if not DENIED.search(text[max(0, m.start() - 40):m.start()]):
                return rule
    return None


def refuse(field: str, *texts: str | None) -> None:
    """Stops the person at once, with the reason, on the field that holds the words."""
    if rule := found(*texts):
        raise invalid(field, rule.message)


CARRIED = frozenset({"precious_metal", "rough_diamond", "explosives", "uranium"})
SELLS = re.compile(r"\b(?:for sale|in stock|sells?|selling|sellers?|we buy|buying|per (?:gram|ounce|oz|carat))\b", re.I)


def refuse_unless_carried(field: str, *texts: str | None) -> None:
    """For a company that moves or stores goods. It may say that it carries gold or explosives with its permit, but it may not sell them."""
    text = "\n".join(t for t in texts if t)
    selling = any(not DENIED.search(text[max(0, m.start() - 40):m.start()]) for m in SELLS.finditer(text))
    if rule := found(*texts, leave_out=frozenset() if selling else CARRIED):
        raise invalid(field, rule.message)


def needs_licence(name: str) -> bool:
    return bool(LICENSED.search(name))

"""Turns what a business wrote into words that can be compared, without any outside service.

"NPK fertilizers for maize, 50 kg bags" becomes the thing itself (fertiliser) and what it is for (maize). Words that mean the same become one word, also from French, Portuguese and Swahili, see app.match_words."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import NamedTuple

MOST, LONGEST = 40, 6000
# These say nothing about the thing itself: office words, packing, amounts and praise.
PLAIN = frozenset("""a about all also an and any are as at available be best brand buy buyer buying by can cheap company deliver delivered delivery demand each for from fresh genuine good goods grade have high hire in is it kilogram kilograms kg litre litres
 looking lots many monthly my need needed needs new of offer offers on or order orders our per please price prices product products provide provider purchase quality quantity range reliable rent rental sale sales season seller selling send service services source stock
 strong supplier suppliers supplies supply that the their them these this to ton tonne tonnes tons top trusted type types unit units urgent urgently use used various want wanted we weekly wholesale will with within year yearly you your
 bag bags bale bales bottle bottles box boxes bulk bunch carton crate crates drum drums pack packs packet packets pallet pallets piece pieces sack sacks tray trays container containers africa african
 le la les de des du et pour en un une nous o os as da do dos das e para com uma um na no ya wa za kwa""".split())
PURPOSE = re.compile(r"\s+(?:for|to|with|from|in|at|pour|para|kwa|avec|com)\s+|[,;:(/|]| - ", re.I)  # what comes after says more about the use than about the thing
WORD = re.compile(r"(?<![a-z0-9_])[a-z][a-z_]+(?![a-z0-9_])")  # never a piece of a code such as "x20b"


class Read(NamedTuple):
    names: list[str]      # the thing itself, from the title
    terms: list[str]      # the same words and those from the description
    head: str | None      # the word that says what it is: "feed" in "cattle feed"


def plain(text: str) -> str:
    """Small letters without accents, so that "Maïs" and "mais" are one word."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def one(word: str) -> str:
    """The singular. Simple on purpose: both sides go through the same rule, so a strange form still meets itself."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ses", "xes", "ches", "shes", "zes")):
        return word[:-2]
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word


class Reader:
    def __init__(self, same: Mapping[str, str]) -> None:
        self.same = {plain(k): v for k, v in same.items()}
        phrases = sorted((k for k in self.same if " " in k), key=len, reverse=True)
        self.phrases = re.compile(r"\b(?:" + "|".join(map(re.escape, phrases)) + r")\b") if phrases else None

    def words(self, text: str) -> list[str]:
        t = plain(text[:LONGEST])
        if self.phrases:
            t = self.phrases.sub(lambda m: f" {self.same[m[0]]} ", t)
        found = (w for w in WORD.findall(t.replace("-", " ")) if w not in PLAIN)
        return list(dict.fromkeys(self.same.get(w) or self.same.get(one(w)) or one(w) for w in found))

    def read(self, title: str, text: str = "") -> Read:
        names: list[str] = []
        for part in PURPOSE.split(title):  # the first part that says something
            if names := self.words(part):
                break
        return Read(names[:12], list(dict.fromkeys([*names, *self.words(title), *self.words(text)]))[:MOST], names[-1] if names else None)

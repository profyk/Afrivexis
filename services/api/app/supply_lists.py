"""What a project usually needs, written by us and the same for everyone. Nothing here is guessed by a machine, and we never suggest an amount: that comes from the plans of the engineer."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

LISTS: list[dict[str, Any]] = [
    {"code": x["code"], "title": x["title"], "words": frozenset(x["words"]), "items": [{"group": g, "title": t, "kind": "product" if k == "machine" else k, "unit": u, "can_hire": k == "machine", "sector": s} for g, t, k, u, s in x["items"]]}
    for x in json.loads(Path(__file__).with_suffix(".json").read_text("utf-8"))]


def shown(x: dict[str, Any]) -> dict[str, Any]:
    return {k: x[k] for k in ("code", "title", "items")}


def best(text: str) -> str | None:
    """The list that fits what somebody wrote. The first word that names a project decides when two lists fit equally well."""
    t = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    said = re.findall(r"[a-z]+", t)
    found = [(sum(w in x["words"] for w in set(said)), -next(i for i, w in enumerate(said) if w in x["words"]), x["code"]) for x in LISTS if x["words"] & set(said)]
    return max(found)[2] if found else None

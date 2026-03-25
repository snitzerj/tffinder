from __future__ import annotations

import json
import re
from typing import Any

from rapidfuzz import fuzz
from unidecode import unidecode

PRICE_RE = re.compile(r"([0-9]+(?:[.,][0-9]{2})?)")
NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_title(value: str) -> str:
    normalized = unidecode(value).lower()
    normalized = NON_ALNUM.sub(" ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def build_cluster_key(title: str) -> str:
    normalized = normalize_title(title)
    tokens = [token for token in normalized.split() if token not in {"the", "an", "a"}]
    return " ".join(tokens)


def fuzzy_equal(a: str, b: str, threshold: int = 82) -> bool:
    return fuzz.token_set_ratio(a, b) >= threshold


def parse_price(value: str) -> float | None:
    if not value:
        return None
    match = PRICE_RE.search(value.replace(",", ""))
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def safe_json_loads(payload: str) -> Any:
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return None

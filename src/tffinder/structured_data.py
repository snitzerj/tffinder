from __future__ import annotations

from typing import Iterator

from bs4 import BeautifulSoup

from .utils import safe_json_loads


def iter_json_ld(soup: BeautifulSoup) -> Iterator[dict]:
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        text = script.string or script.text
        if not text:
            continue
        data = safe_json_loads(text.strip())
        if data is None:
            continue
        if isinstance(data, dict):
            yield from _flatten_dict(data)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    yield from _flatten_dict(item)


def _flatten_dict(payload: dict) -> Iterator[dict]:
    if payload.get("@type") in {"Product", "Offer", "ListItem", "ItemList"}:
        yield payload
    for value in payload.values():
        if isinstance(value, dict):
            yield from _flatten_dict(value)
        elif isinstance(value, list):
            for element in value:
                if isinstance(element, dict):
                    yield from _flatten_dict(element)

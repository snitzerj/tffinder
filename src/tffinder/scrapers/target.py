from __future__ import annotations

import json
import re
from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig

STATE_RE = re.compile(r"window\.__PRELOADED_STATE__\s*=\s*({.*?})</script>", re.DOTALL)


class TargetScraper(BaseScraper):
    config = ScraperConfig(retailer="Target", base_url="https://www.target.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/s?searchTerm={query.replace(' ', '+')}+transformers"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        html = str(soup)
        match = STATE_RE.search(html)
        if match:
            try:
                data = json.loads(match.group(1))
                yield from self._parse_state(data)
                return
            except json.JSONDecodeError:
                pass
        cards = soup.select("li[data-test='list-entry-product-card']")
        for card in cards:
            title_el = card.select_one("a[data-test='product-title']")
            price_el = card.select_one("span[data-test='current-price']")
            rating_el = card.select_one("div[data-test='ratings'] span")
            reviews_el = card.select_one("div[data-test='ratings'] a")
            title = title_el.text.strip() if title_el else "Unknown"
            href = title_el["href"] if title_el else ""
            rating = None
            reviews = None
            if rating_el:
                try:
                    rating = float(rating_el.text.split(" ")[0])
                except ValueError:
                    pass
            if reviews_el:
                try:
                    reviews = int(re.sub(r"[^0-9]", "", reviews_el.text))
                except ValueError:
                    pass
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=parse_price(price_el.text if price_el else ""),
                currency="USD",
                url=self.absolutize(href),
                rating=rating,
                reviews_count=reviews,
                raw_price=price_el.text if price_el else None,
            )

    def _parse_state(self, state: dict) -> Iterable[Listing]:
        search = state.get("search", {})
        results = search.get("products", {}).get("items", [])
        for item in results:
            product = item.get("item") or item
            price = (product.get("price") or {}).get("currentRetail")
            try:
                price_value = float(price) if price is not None else None
            except (TypeError, ValueError):
                price_value = None
            yield Listing(
                retailer=self.retailer,
                title=product.get("title") or product.get("name") or "Unknown",
                price=price_value,
                currency="USD",
                url=self.absolutize(product.get("url") or ""),
                rating=product.get("averageRating"),
                reviews_count=product.get("totalReviews"),
                raw_price=str(price) if price is not None else None,
            )

from __future__ import annotations

import json
import re
from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig

STATE_RE = re.compile(r"window\.__WML_REDUX_INITIAL_STATE__\s*=\s*({.*})\s*;", re.DOTALL)


class WalmartScraper(BaseScraper):
    config = ScraperConfig(retailer="Walmart", base_url="https://www.walmart.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/search?q={query.replace(' ', '+')}+transformers"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        script = soup.find("script", string=STATE_RE)
        if script:
            match = STATE_RE.search(script.string or "")
            if match:
                try:
                    data = json.loads(match.group(1))
                    yield from self._parse_state(data)
                    return
                except json.JSONDecodeError:
                    pass
        # fallback to HTML parsing
        cards = soup.select("div[data-automation-id='search-product-card']")
        for card in cards:
            title_el = card.select_one("a[data-automation-id='product-title'] span")
            if not title_el:
                continue
            title = title_el.text.strip()
            href_el = card.select_one("a[data-automation-id='product-title']")
            href = href_el["href"] if href_el else ""
            price_el = card.select_one("span[data-automation-id='product-price']") or card.select_one("span[data-automation-id='price-score']")
            price_text = price_el.text if price_el else ""
            rating_el = card.select_one("span[data-automation-id='rating-value']")
            reviews_el = card.select_one("span[data-automation-id='review-count']")
            rating = None
            reviews = None
            if rating_el:
                try:
                    rating = float(rating_el.text)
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
                price=parse_price(price_text),
                currency="USD",
                url=self.absolutize(href),
                rating=rating,
                reviews_count=reviews,
                raw_price=price_text,
            )

    def _parse_state(self, data: dict) -> Iterable[Listing]:
        items = (
            data.get("search", {})
            .get("products", {})
            .get("items", {})
            .get("ids", [])
        )
        details = data.get("entities", {}).get("items", {})
        for item_id in items:
            obj = details.get(item_id)
            if not obj:
                continue
            product = obj.get("product", {})
            offer = obj.get("priceInfo", {}).get("currentPrice", {})
            product_name = product.get("productName") or product.get("name")
            price = offer.get("price")
            try:
                price_value = float(price) if price is not None else None
            except (TypeError, ValueError):
                price_value = None
            yield Listing(
                retailer=self.retailer,
                title=product_name or "Unknown",
                price=price_value,
                currency="USD",
                url=self.absolutize(obj.get("canonicalUrl") or obj.get("productPageUrl") or ""),
                rating=obj.get("rating"),
                reviews_count=obj.get("numberOfReviews"),
                raw_price=str(price) if price is not None else None,
            )

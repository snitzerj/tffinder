from __future__ import annotations

from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig


class BigBadToyStoreScraper(BaseScraper):
    config = ScraperConfig(retailer="BigBadToyStore", base_url="https://www.bigbadtoystore.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/Search?SearchText={query.replace(' ', '+')}"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        cards = soup.select("a.product-card")
        for card in cards:
            title_el = card.select_one(".product-card-title")
            title = (card.get("aria-label") or (title_el.text if title_el else "")).strip() or "Unknown"
            href = card.get("href", "")
            price_el = card.select_one(".product-card-price")
            price_text = price_el.get_text(" ", strip=True) if price_el else ""
            image_el = card.select_one(".product-card-img img")
            image_url = image_el.get("src") if image_el else None
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=parse_price(price_text),
                currency="USD",
                url=self.absolutize(href),
                metadata={"image": self.absolutize(image_url) if image_url else None},
                raw_price=price_text,
            )

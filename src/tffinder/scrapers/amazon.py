from __future__ import annotations

from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig


class AmazonScraper(BaseScraper):
    config = ScraperConfig(retailer="Amazon", base_url="https://www.amazon.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/s?k={query.replace(' ', '+')}+transformers"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        cards = soup.select("div.s-result-item[data-component-type='s-search-result']")
        for card in cards:
            title_el = card.select_one("h2 a span")
            if not title_el:
                continue
            title = title_el.text.strip()
            url_el = card.select_one("h2 a")
            href = url_el["href"] if url_el else ""
            price_whole = card.select_one("span.a-price-whole")
            price_fraction = card.select_one("span.a-price-fraction")
            price_text = ""
            if price_whole:
                price_text = price_whole.text.replace(",", "")
                if price_fraction:
                    price_text += f".{price_fraction.text.strip()}"
            price = parse_price(price_text)
            rating_el = card.select_one("span.a-icon-alt")
            rating = None
            if rating_el and "out of" in rating_el.text:
                try:
                    rating = float(rating_el.text.split(" out of ")[0])
                except ValueError:
                    rating = None
            reviews_el = card.select_one("span.a-size-base.s-underline-text")
            reviews_count = None
            if reviews_el:
                try:
                    reviews_count = int(reviews_el.text.replace(",", ""))
                except ValueError:
                    reviews_count = None
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=price,
                currency="USD",
                url=self.absolutize(href),
                rating=rating,
                reviews_count=reviews_count,
                raw_price=price_text or None,
            )

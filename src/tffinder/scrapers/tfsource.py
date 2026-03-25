from __future__ import annotations

from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig


class TFSourceScraper(BaseScraper):
    config = ScraperConfig(retailer="TFSource", base_url="https://www.tfsource.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/search/view/status/5/?search_fld={query.replace(' ', '+')}"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        cards = soup.select(".category-products-section .card")
        for card in cards:
            title_el = card.select_one(".product--name a")
            price_el = card.select_one(".product--price h5")
            rating_el = card.select_one(".rating")
            reviews_el = card.select_one(".rating--wrapper h6")
            image_el = card.select_one(".product--img img")
            title = title_el.text.strip() if title_el else "Unknown"
            href = title_el.get("href", "") if title_el else ""
            price_text = price_el.get_text(strip=True) if price_el else ""
            rating = None
            if rating_el and rating_el.has_attr("data-rating_format"):
                try:
                    rating = float(rating_el["data-rating_format"].split("-")[-1])
                except ValueError:
                    rating = None
            reviews = None
            if reviews_el:
                digits = "".join(ch for ch in reviews_el.text if ch.isdigit())
                if digits:
                    try:
                        reviews = int(digits)
                    except ValueError:
                        reviews = None
            image_url = None
            if image_el:
                image_url = image_el.get("src")
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=parse_price(price_text),
                currency="USD",
                url=self.absolutize(href),
                rating=rating,
                reviews_count=reviews,
                metadata={"image": image_url},
                raw_price=price_text,
            )

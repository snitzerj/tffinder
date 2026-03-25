from __future__ import annotations

from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..utils import parse_price
from .base import BaseScraper, ScraperConfig


class ShowZScraper(BaseScraper):
    config = ScraperConfig(retailer="ShowZStore", base_url="https://www.showzstore.com")

    def build_search_url(self, query: str) -> str:
        return f"{self.config.base_url}/search/?Keyword={query.replace(' ', '+')}"

    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        cards = soup.select("#prod_list .prod_box")
        for card in cards:
            title_el = card.select_one(".prod_name a")
            price_el = card.select_one(".price_data")
            review_el = card.select_one(".review_count")
            image_el = card.select_one(".prod_box_pic img")
            title = title_el.text.strip() if title_el else "Unknown"
            url = title_el.get("href", "") if title_el else ""
            price_text = price_el.text.strip() if price_el else ""
            reviews = None
            if review_el:
                digits = "".join(ch for ch in review_el.text if ch.isdigit())
                if digits:
                    try:
                        reviews = int(digits)
                    except ValueError:
                        reviews = None
            image_url = None
            if image_el:
                image_url = image_el.get("data-srcset") or image_el.get("src")
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=parse_price(price_text),
                currency="USD",
                url=self.absolutize(url),
                reviews_count=reviews,
                metadata={"image": self.absolutize(image_url) if image_url else None},
                raw_price=price_text,
            )

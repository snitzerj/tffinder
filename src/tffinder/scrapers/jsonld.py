from __future__ import annotations

from typing import Iterable

from bs4 import BeautifulSoup

from ..models import Listing
from ..structured_data import iter_json_ld
from ..utils import parse_price
from .base import BaseScraper


class JSONLDScraper(BaseScraper):
    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        for node in iter_json_ld(soup):
            if node.get("@type") not in {"Product", "ListItem"}:
                continue
            product = node.get("item") if node.get("@type") == "ListItem" else node
            title = product.get("name") or product.get("item") or "Unknown"
            url = product.get("url") or node.get("url") or ""
            offers = product.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0]
            price = parse_price(offers.get("price") or offers.get("priceSpecification", {}).get("price") or "")
            currency = offers.get("priceCurrency") or offers.get("priceSpecification", {}).get("priceCurrency") or "USD"
            rating = None
            aggregate = product.get("aggregateRating") or {}
            try:
                rating = float(aggregate.get("ratingValue")) if aggregate.get("ratingValue") else None
            except (TypeError, ValueError):
                rating = None
            reviews_count = None
            try:
                reviews_count = int(aggregate.get("reviewCount")) if aggregate.get("reviewCount") else None
            except (TypeError, ValueError):
                reviews_count = None
            yield Listing(
                retailer=self.retailer,
                title=title,
                price=price,
                currency=currency,
                url=self.absolutize(url) if url else "",
                rating=rating,
                reviews_count=reviews_count,
                raw_price=offers.get("price"),
            )

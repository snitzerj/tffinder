from __future__ import annotations

import asyncio
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

import aiohttp
from bs4 import BeautifulSoup

from ..models import Listing
from ..politeness import RequestLimiter
from ..structured_data import iter_json_ld
from ..utils import parse_price

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ScraperConfig:
    retailer: str
    base_url: str


class BaseScraper(ABC):
    config: ScraperConfig

    def __init__(
        self,
        session: aiohttp.ClientSession,
        limit: int = 5,
        limiter: RequestLimiter | None = None,
        debug_html_dir: str | None = None,
    ):
        self.session = session
        self.limit = limit
        self.limiter = limiter or RequestLimiter()
        self.debug_html_dir = Path(debug_html_dir) if debug_html_dir else None

    @property
    def retailer(self) -> str:
        return self.config.retailer

    async def fetch(self, url: str) -> str:
        timeout = aiohttp.ClientTimeout(total=25)
        logger.debug("[%s] Fetching %s", self.retailer, url)
        html = await self.limiter.fetch(
            self.session,
            url,
            headers=DEFAULT_HEADERS,
            timeout=timeout,
        )
        logger.debug("[%s] Received %d bytes", self.retailer, len(html))
        return html

    async def search(self, query: str) -> List[Listing]:
        url = self.build_search_url(query)
        logger.info("[%s] Searching for '%s' -> %s", self.retailer, query, url)
        html = await self.fetch(url)
        if self.debug_html_dir:
            self._dump_html(query, html)
        return self.parse_html(html)[: self.limit]

    def parse_html(self, html: str) -> List[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        parsed = list(self.parse(soup))
        if not parsed:
            logger.debug("[%s] No HTML matches, trying structured data", self.retailer)
            parsed = list(self.parse_structured_data(soup))
        logger.info("[%s] Parsed %d listing(s)", self.retailer, len(parsed))
        return parsed

    @abstractmethod
    def build_search_url(self, query: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def parse(self, soup: BeautifulSoup) -> Iterable[Listing]:
        raise NotImplementedError

    def parse_structured_data(self, soup: BeautifulSoup) -> Iterable[Listing]:
        for node in iter_json_ld(soup):
            node_type = node.get("@type")
            if node_type == "ItemList":
                elements = node.get("itemListElement") or []
                for element in elements:
                    if isinstance(element, dict):
                        yield from self._listing_from_node(element)
                continue
            if node_type not in {"Product", "ListItem"}:
                continue
            yield from self._listing_from_node(node)

    def _listing_from_node(self, node: dict) -> Iterable[Listing]:
        product = node.get("item") if node.get("@type") == "ListItem" else node
        title = product.get("name") or product.get("item") or "Unknown"
        url = product.get("url") or node.get("url") or ""
        offers = product.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        spec = offers.get("priceSpecification") or {}
        price_value = offers.get("price") or spec.get("price")
        currency = offers.get("priceCurrency") or spec.get("priceCurrency") or "USD"
        rating = None
        reviews_count = None
        aggregate = product.get("aggregateRating") or {}
        try:
            rating = float(aggregate.get("ratingValue")) if aggregate.get("ratingValue") else None
        except (TypeError, ValueError):
            rating = None
        try:
            reviews_count = int(aggregate.get("reviewCount")) if aggregate.get("reviewCount") else None
        except (TypeError, ValueError):
            reviews_count = None
        yield Listing(
            retailer=self.retailer,
            title=title,
            price=parse_price(str(price_value) if price_value is not None else ""),
            currency=currency,
            url=self.absolutize(url) if url else "",
            rating=rating,
            reviews_count=reviews_count,
            raw_price=str(price_value) if price_value is not None else None,
        )

    def _dump_html(self, query: str, html: str) -> None:
        try:
            self.debug_html_dir.mkdir(parents=True, exist_ok=True)
            safe_query = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-") or "query"
            filename = f"{self.retailer.lower()}_{safe_query}.html"
            path = self.debug_html_dir / filename
            path.write_text(html)
            logger.debug("[%s] Dumped HTML to %s", self.retailer, path)
        except Exception as exc:
            logger.error("[%s] Failed to dump HTML: %s", self.retailer, exc)

    def absolutize(self, path: str) -> str:
        if path.startswith("http"):
            return path
        return f"{self.config.base_url.rstrip('/')}/{path.lstrip('/')}"


async def gather_listings(scrapers: Iterable[BaseScraper], query: str) -> List[Listing]:
    tasks = [scraper.search(query) for scraper in scrapers]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    listings: List[Listing] = []
    for scraper, result in zip(scrapers, results):
        if isinstance(result, Exception):
            logger.error("[%s] Failed: %s", scraper.retailer, result)
            listings.append(
                Listing(
                    retailer=scraper.retailer,
                    title="Failed to fetch",
                    price=None,
                    currency="USD",
                    url="",
                    metadata={"error": str(result)},
                )
            )
            continue
        listings.extend(result)
    return listings

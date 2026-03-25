from __future__ import annotations

from typing import Iterable
from urllib.parse import urlencode

import aiohttp

from ..models import Listing
from ..utils import parse_price, safe_json_loads
from .base import BaseScraper, ScraperConfig, DEFAULT_HEADERS


class TFSafariScraper(BaseScraper):
    config = ScraperConfig(retailer="TFSafari", base_url="https://www.tfsafari.com")

    def build_search_url(self, query: str) -> str:
        params = {
            "q": query,
            "resources[type]": "product",
            "resources[limit]": str(self.limit),
            "resources[options][unavailable_products]": "last",
        }
        return f"{self.config.base_url}/search/suggest.json?{urlencode(params)}"

    async def search(self, query: str) -> Iterable[Listing]:
        url = self.build_search_url(query)
        timeout = aiohttp.ClientTimeout(total=20)
        headers = DEFAULT_HEADERS | {"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
        payload = await self.limiter.fetch(
            self.session,
            url,
            headers=headers,
            timeout=timeout,
        )
        data = safe_json_loads(payload) or {}
        products = data.get("resources", {}).get("results", {}).get("products", [])
        listings: list[Listing] = []
        for product in products:
            title = product.get("title") or "Unknown"
            url = product.get("url") or product.get("handle") or ""
            price_text = product.get("price") or ""
            image_url = product.get("image")
            listings.append(
                Listing(
                    retailer=self.retailer,
                    title=title,
                    price=parse_price(str(price_text)),
                    currency="USD",
                    url=self.absolutize(url),
                    metadata={"image": image_url},
                    raw_price=str(price_text) if price_text else None,
                )
            )
        return listings

    def parse(self, soup):
        return []

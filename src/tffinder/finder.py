from __future__ import annotations

import asyncio
import logging
import ssl
from typing import Iterable, List, Sequence

import aiohttp
import certifi

from .models import ComparisonGroup, Listing
from .politeness import PoliteSettings, RequestLimiter
from .scrapers.amazon import AmazonScraper
from .scrapers.bbts import BigBadToyStoreScraper
from .scrapers.base import BaseScraper, gather_listings
from .scrapers.showzstore import ShowZScraper
from .scrapers.target import TargetScraper
from .scrapers.tfdirect import TFDirectScraper
from .scrapers.tfsource import TFSourceScraper
from .scrapers.tfsafari import TFSafariScraper
from .scrapers.walmart import WalmartScraper
from .storage import ListingStore
from .utils import build_cluster_key, fuzzy_equal

logger = logging.getLogger(__name__)


class TransformerFinder:
    def __init__(
        self,
        limit_per_retailer: int = 5,
        store: ListingStore | None = None,
        cache_ttl_minutes: int = 240,
        polite_settings: PoliteSettings | None = None,
        debug_html_dir: str | None = None,
    ):
        self.limit_per_retailer = limit_per_retailer
        self.store = store
        self.cache_ttl_minutes = cache_ttl_minutes
        self.request_limiter = RequestLimiter(polite_settings)
        self.debug_html_dir = debug_html_dir

    async def _search_async(self, query: str) -> Sequence[Listing]:
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        async with aiohttp.ClientSession(connector=connector) as session:
            scrapers: List[BaseScraper] = [
                AmazonScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                TargetScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                WalmartScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                BigBadToyStoreScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                TFSourceScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                ShowZScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                TFDirectScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
                TFSafariScraper(session, self.limit_per_retailer, self.request_limiter, self.debug_html_dir),
            ]
            return await gather_listings(scrapers, query)

    async def search_with_cache_info(
        self, query: str, use_cache: bool = True
    ) -> tuple[Sequence[Listing], bool]:
        if self.store and use_cache:
            cached = self.store.load(query, self.cache_ttl_minutes)
            if cached:
                logger.info("Cache hit for '%s'", query)
                return cached, True
        logger.info("Cache miss for '%s' (refresh=%s)", query, not use_cache)
        results = await self._search_async(query)
        if self.store:
            self.store.save(query, results)
        return results, False

    async def search_cached_async(self, query: str, use_cache: bool = True) -> Sequence[Listing]:
        results, _ = await self.search_with_cache_info(query, use_cache=use_cache)
        return results

    def search(self, query: str, use_cache: bool = True) -> Sequence[Listing]:
        return asyncio.run(self.search_cached_async(query, use_cache=use_cache))

    async def search_async(self, query: str) -> Sequence[Listing]:
        return await self._search_async(query)

    def build_groups(self, listings: Iterable[Listing]) -> List[ComparisonGroup]:
        groups: list[tuple[str, List[Listing]]] = []
        for listing in listings:
            key = build_cluster_key(listing.title)
            if not key:
                logger.debug("Skipping listing without key: %s", listing)
                continue
            matched = False
            for idx, (existing_key, items) in enumerate(groups):
                if fuzzy_equal(existing_key, key):
                    items.append(listing)
                    matched = True
                    break
            if not matched:
                logger.debug("Creating new group for key '%s'", key)
                groups.append((key, [listing]))
        comparison_groups = [ComparisonGroup(canonical_name=items[0].title, listings=items) for _, items in groups]
        comparison_groups.sort(key=lambda group: group.cheapest.price if group.cheapest and group.cheapest.price else float("inf"))
        return comparison_groups

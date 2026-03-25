from __future__ import annotations

import asyncio
import logging
from typing import Iterable, Sequence

import aiohttp
import ssl
import certifi
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import SessionLocal
from ..db.models import RetailerListing
from ..models import Listing
from ..politeness import RequestLimiter
from ..scrapers.base import BaseScraper
from ..scrapers.tfsafari import TFSafariScraper
from ..similarity.matcher import link_listings
from ..utils import build_cluster_key
from .plans import BBTSPlan, HarvestPlan, HarvestRequest, ShowZPlan, TFSafariPlan, TFDirectPlan, TFSourcePlan

logger = logging.getLogger(__name__)

DEFAULT_PLANS: Sequence[HarvestPlan] = (
    BBTSPlan(),
    TFSourcePlan(),
    ShowZPlan(),
    TFDirectPlan(),
    TFSafariPlan(),
)


class HarvestService:
    def __init__(self, plans: Sequence[HarvestPlan] | None = None):
        self.plans = plans or DEFAULT_PLANS
        self._limiter = RequestLimiter()

    async def run(self) -> None:
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        async with aiohttp.ClientSession(connector=connector) as session:
            for plan in self.plans:
                scraper: BaseScraper = plan.scraper_cls(session, limit=100, limiter=self._limiter)
                await self._run_plan(scraper, plan)

    async def _run_plan(self, scraper: BaseScraper, plan: HarvestPlan) -> None:
        logger.info("[harvest] Starting %s", scraper.retailer)
        async with SessionLocal() as db:
            for request in plan.iter_requests():
                listings = await self._fetch_page(scraper, request)
                if not listings:
                    break
                await self._persist_listings(db, listings)
            await db.commit()

    async def _fetch_page(self, scraper: BaseScraper, request: HarvestRequest) -> list[Listing]:
        logger.info("[harvest] %s -> %s", scraper.retailer, request.label)
        if isinstance(scraper, TFSafariScraper) and request.search_term:
            return await scraper.search(request.search_term)
        html = await scraper.fetch(request.url)
        return scraper.parse_html(html)

    async def _persist_listings(self, session: AsyncSession, listings: Iterable[Listing]) -> None:
        db_objects: list[RetailerListing] = []
        for listing in listings:
            db_listing = await self._upsert_listing(session, listing)
            db_objects.append(db_listing)
        await link_listings(session, db_objects)

    async def _upsert_listing(self, session: AsyncSession, listing: Listing) -> RetailerListing:
        stmt = select(RetailerListing).where(
            RetailerListing.retailer == listing.retailer,
            RetailerListing.url == listing.url,
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()
        image_url = (listing.metadata or {}).get("image") if listing.metadata else None
        if existing:
            existing.title = listing.title
            existing.price = listing.price
            existing.currency = listing.currency
            existing.rating = listing.rating
            existing.reviews_count = listing.reviews_count
            existing.image_url = image_url or existing.image_url
            return existing
        db_listing = RetailerListing(
            retailer=listing.retailer,
            title=listing.title,
            normalized_title=build_cluster_key(listing.title),
            url=listing.url,
            price=listing.price,
            currency=listing.currency,
            image_url=image_url,
            rating=listing.rating,
            reviews_count=listing.reviews_count,
        )
        session.add(db_listing)
        await session.flush()
        return db_listing


async def run_harvest() -> None:
    service = HarvestService()
    await service.run()

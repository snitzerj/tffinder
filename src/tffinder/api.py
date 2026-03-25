from __future__ import annotations

from typing import List

from fastapi import Depends, FastAPI, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from .db.database import get_session
from .db.models import Product, RetailerListing
from .finder import TransformerFinder
from .models import Listing
from .storage import ListingStore
from .utils import build_cluster_key

store = ListingStore()
finder = TransformerFinder(store=store)
app = FastAPI(title="TFFinder API", version="0.1.0")


class ListingSchema(BaseModel):
    retailer: str
    title: str
    price: float | None
    currency: str
    url: str
    rating: float | None
    reviews_count: int | None
    raw_price: str | None


class GroupSchema(BaseModel):
    canonical_name: str
    cheapest: ListingSchema | None
    aggregated_rating: float | None
    total_reviews: int
    listings: List[ListingSchema]


class ErrorSchema(BaseModel):
    retailer: str
    message: str


class SearchResponse(BaseModel):
    query: str
    cached: bool
    groups: List[GroupSchema]
    errors: List[ErrorSchema]


class ListingSummary(BaseModel):
    retailer: str
    price: float | None
    url: str
    rating: float | None


class RecommendationSchema(BaseModel):
    product_id: str
    name: str
    hero_image: str | None
    listings: List[ListingSummary]


def serialize_listing(listing: Listing) -> ListingSchema:
    return ListingSchema(
        retailer=listing.retailer,
        title=listing.title,
        price=listing.price,
        currency=listing.currency,
        url=listing.url,
        rating=listing.rating,
        reviews_count=listing.reviews_count,
        raw_price=listing.raw_price,
    )


def serialize_listing_summary(listing: RetailerListing) -> ListingSummary:
    return ListingSummary(
        retailer=listing.retailer,
        price=listing.price,
        url=listing.url,
        rating=listing.rating,
    )


@app.get("/api/search", response_model=SearchResponse)
async def api_search(
    query: str = Query(..., min_length=2, description="Transformers figure to search"),
    refresh: bool = Query(False, description="Force a refetch and bypass cache"),
):
    listings, cached = await finder.search_with_cache_info(query, use_cache=not refresh)
    errors = [
        ErrorSchema(retailer=item.retailer, message=item.metadata.get("error", "Unknown error"))
        for item in listings
        if item.metadata.get("error")
    ]
    valid = [item for item in listings if not item.metadata.get("error")]
    groups = finder.build_groups(valid)
    group_payload = [
        GroupSchema(
            canonical_name=group.canonical_name,
            cheapest=serialize_listing(group.cheapest) if group.cheapest else None,
            aggregated_rating=group.aggregated_rating,
            total_reviews=group.total_reviews,
            listings=[serialize_listing(listing) for listing in group.listings],
        )
        for group in groups
    ]
    return SearchResponse(query=query, cached=cached, groups=group_payload, errors=errors)


@app.get("/api/recommendations", response_model=List[RecommendationSchema])
async def api_recommendations(
    limit: int = Query(6, ge=1, le=24),
    session: AsyncSession = Depends(get_session),
):
    stmt = (
        select(Product, func.count(RetailerListing.id).label("listing_count"))
        .join(RetailerListing, Product.id == RetailerListing.product_id, isouter=True)
        .group_by(Product.id)
        .order_by(func.count(RetailerListing.id).desc(), Product.created_at.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    products = [row[0] for row in result.fetchall()]
    payload: list[RecommendationSchema] = []
    for product in products:
        listings_result = await session.execute(
            select(RetailerListing)
            .where(RetailerListing.product_id == product.id)
            .order_by(RetailerListing.price.is_(None), RetailerListing.price)
            .limit(5)
        )
        listings = [row[0] for row in listings_result.fetchall()]
        payload.append(
            RecommendationSchema(
                product_id=product.id,
                name=product.name,
                hero_image=product.hero_image,
                listings=[serialize_listing_summary(listing) for listing in listings],
            )
        )
    return payload


@app.get("/api/products", response_model=List[RecommendationSchema])
async def api_products(
    query: str = Query(..., min_length=2),
    session: AsyncSession = Depends(get_session),
):
    normalized = build_cluster_key(query)
    pattern = f"%{normalized}%"
    stmt = (
        select(Product)
        .where(func.lower(Product.normalized_name).like(pattern))
        .order_by(Product.updated_at.desc())
        .limit(20)
    )
    result = await session.execute(stmt)
    products = [row[0] for row in result.fetchall()]
    data: list[RecommendationSchema] = []
    for product in products:
        listings_result = await session.execute(
            select(RetailerListing)
            .where(RetailerListing.product_id == product.id)
            .order_by(RetailerListing.price.is_(None), RetailerListing.price)
        )
        listings = [row[0] for row in listings_result.fetchall()]
        data.append(
            RecommendationSchema(
                product_id=product.id,
                name=product.name,
                hero_image=product.hero_image,
                listings=[serialize_listing_summary(listing) for listing in listings],
            )
        )
    return data

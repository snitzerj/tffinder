from __future__ import annotations

from typing import List

from fastapi import FastAPI, Query
from pydantic import BaseModel

from .finder import TransformerFinder
from .models import Listing
from .storage import ListingStore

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

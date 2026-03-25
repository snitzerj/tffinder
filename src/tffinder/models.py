from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Sequence


@dataclass(slots=True)
class Listing:
    retailer: str
    title: str
    price: Optional[float]
    currency: str
    url: str
    rating: Optional[float] = None
    reviews_count: Optional[int] = None
    raw_price: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def price_or_inf(self) -> float:
        return self.price if self.price is not None else float("inf")


@dataclass(slots=True)
class ComparisonGroup:
    canonical_name: str
    listings: Sequence[Listing]

    @property
    def cheapest(self) -> Optional[Listing]:
        priced = [listing for listing in self.listings if listing.price is not None]
        if not priced:
            return None
        return min(priced, key=lambda item: item.price_or_inf())

    @property
    def aggregated_rating(self) -> Optional[float]:
        rated = [listing for listing in self.listings if listing.rating]
        if not rated:
            return None
        return sum(item.rating for item in rated if item.rating) / len(rated)

    @property
    def total_reviews(self) -> int:
        return sum(item.reviews_count or 0 for item in self.listings)

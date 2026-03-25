from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .vector import Embedding


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str]
    normalized_name: Mapped[str]
    embedding: Mapped[list[float] | None] = mapped_column(Embedding(128))
    hero_image: Mapped[Optional[str]] = mapped_column(Text())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    listings: Mapped[list[RetailerListing]] = relationship(back_populates="product")


class RetailerListing(Base):
    __tablename__ = "retailer_listings"

    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: str(uuid4()))
    retailer: Mapped[str]
    title: Mapped[str]
    normalized_title: Mapped[str]
    url: Mapped[str]
    price: Mapped[Optional[float]] = mapped_column(Float)
    currency: Mapped[str]
    image_url: Mapped[Optional[str]]
    rating: Mapped[Optional[float]] = mapped_column(Float)
    reviews_count: Mapped[Optional[int]]
    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    product_id: Mapped[Optional[str]] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))

    product: Mapped[Optional[Product]] = relationship(back_populates="listings")

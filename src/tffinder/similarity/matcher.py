from __future__ import annotations

from datetime import datetime
from typing import Iterable, Sequence

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import Product, RetailerListing
from ..utils import build_cluster_key
from .embed import hashed_embedding

SIMILARITY_THRESHOLD = 0.25


def _distance_clause(column, embedding):
    distance_op = getattr(column, "cosine_distance", None)
    if distance_op:
        return distance_op(embedding)
    return None


async def _candidates(session: AsyncSession, embedding: list[float]) -> Sequence[Product]:
    bind = session.get_bind()
    clause = _distance_clause(Product.embedding, embedding)
    if clause is not None and bind.dialect.name == "postgresql":
        stmt: Select[tuple[Product]] = select(Product).order_by(clause).limit(5)
        result = await session.execute(stmt)
        return [row[0] for row in result.fetchall()]
    result = await session.execute(select(Product))
    products = [row[0] for row in result.fetchall()]
    scored: list[tuple[float, Product]] = []
    for product in products:
        if not product.embedding:
            continue
        distance = _cosine_distance(product.embedding, embedding)
        scored.append((distance, product))
    scored.sort(key=lambda item: item[0])
    return [product for _, product in scored[:5]]


def _cosine_distance(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5 or 1.0
    norm_b = sum(x * x for x in b) ** 0.5 or 1.0
    similarity = dot / (norm_a * norm_b)
    return 1 - similarity


async def link_listing(session: AsyncSession, listing: RetailerListing) -> Product:
    embedding = hashed_embedding(listing.title)
    candidates = await _candidates(session, embedding)
    normalized_name = build_cluster_key(listing.title)
    for candidate in candidates:
        if not candidate.embedding:
            continue
        distance = _cosine_distance(candidate.embedding, embedding)
        if distance <= SIMILARITY_THRESHOLD:
            listing.product_id = candidate.id
            if not candidate.hero_image and listing.image_url:
                candidate.hero_image = listing.image_url
            candidate.updated_at = datetime.utcnow()
            return candidate
    product = Product(
        name=listing.title,
        normalized_name=normalized_name,
        embedding=embedding,
        hero_image=listing.image_url,
    )
    session.add(product)
    await session.flush()
    listing.product_id = product.id
    return product


async def link_listings(session: AsyncSession, listings: Iterable[RetailerListing]) -> None:
    for listing in listings:
        await link_listing(session, listing)

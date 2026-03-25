import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tffinder.db.models import Product, RetailerListing
from tffinder.similarity.matcher import link_listings


@pytest.mark.asyncio
async def test_link_listings_creates_product(test_session: AsyncSession):
    listing = RetailerListing(
        retailer="TestShop",
        title="Planet X Pluto",
        normalized_title="planet x pluto",
        url="https://example.com/pluto",
        price=199.99,
        currency="USD",
        image_url="https://example.com/pluto.jpg",
    )
    test_session.add(listing)
    await test_session.flush()

    await link_listings(test_session, [listing])
    await test_session.commit()

    products = (await test_session.execute(Product.__table__.select())).fetchall()
    assert len(products) == 1
    assert listing.product_id is not None

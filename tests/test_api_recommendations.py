import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from tffinder.api import app
from tffinder.db.database import get_session
from tffinder.db.models import Product, RetailerListing
from tffinder.similarity.embed import hashed_embedding
from tffinder.utils import build_cluster_key


@pytest.mark.asyncio
async def test_recommendations_endpoint(monkeypatch, test_session: AsyncSession):
    async def _get_session_override():
        yield test_session

    app.dependency_overrides[get_session] = _get_session_override

    product = Product(
        name="Legacy Optimus Prime",
        normalized_name=build_cluster_key("Legacy Optimus Prime"),
        embedding=hashed_embedding("Legacy Optimus Prime"),
        hero_image="https://example.com/optimus.png",
    )
    listing = RetailerListing(
        retailer="Test",
        title="Legacy Optimus Prime",
        normalized_title=build_cluster_key("Legacy Optimus Prime"),
        url="https://example.com/listing",
        price=49.99,
        currency="USD",
        image_url="https://example.com/optimus.png",
        product=product,
    )
    test_session.add_all([product, listing])
    await test_session.commit()

    client = TestClient(app)
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    data = response.json()
    assert data[0]["name"] == "Legacy Optimus Prime"
    assert data[0]["listings"][0]["price"] == 49.99

    app.dependency_overrides.clear()

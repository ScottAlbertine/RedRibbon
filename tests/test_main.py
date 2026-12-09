from collections.abc import AsyncIterator

from httpx2 import ASGITransport, AsyncClient
import pytest

from demo.main import app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test",
    ) as client:
        yield client


async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")
    assert response.status_code == 404


async def test_no_fuzzy_revisions(client: AsyncClient) -> None:
    response = await client.get("/2025-06-16/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'2025-06-16' is not a valid revision"}


async def test_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/2025-05-15/some-path")
    assert response.status_code == 404


async def test_exact_match(client: AsyncClient) -> None:
    response = await client.get("/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-07-15",
    }


async def test_new_revision(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-08-15",
        "requested_revision": "2025-08-15",
    }


async def test_new_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-09-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-08-15", "requested_revision": "2025-09-15",
    }


@pytest.mark.parametrize("revision", ["garbage", "", "2025-13-45"])
async def test_malformed_revision_path_returns_400(
    client: AsyncClient, revision: str,
) -> None:
    response = await client.get(f"/{revision}/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'{revision}' is not a valid revision"}


async def test_routing_still_works(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-other-path")
    assert response.status_code == 200
    assert response.json() == {
        "other_behavior": "2025-08-15", "requested_revision": "2025-08-15",
    }

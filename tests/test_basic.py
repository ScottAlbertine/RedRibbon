"""Tests for the core revision-matching behavior of a
:class:`~router.RevisionRouter`: exact matches, fall back to older revisions,
no fall forward, malformed and missing revisions, and method disambiguation.
"""

from collections.abc import AsyncIterator, Callable
from typing import Any

from fastapi import FastAPI
from httpx2 import AsyncClient
import pytest

from deps import ClientRevision
from router import RevisionRouter

# --- The app under test ---------------------------------------------------------

app = FastAPI()
router = RevisionRouter()


@router.get("/2025-06-15/some-path")
async def get_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-06-15"}


@router.get("/2025-08-15/some-path")
async def get_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-08-15"}


@router.post("/2025-08-15/some-path")
async def create_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "create 2025-08-15"}


@router.get("/2025-08-15/some-other-path")
async def get_other_data(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "other_behavior": "2025-08-15"}


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")
    assert response.status_code == 404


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


@pytest.mark.parametrize("revision", ["garbage", "2025-13-45"])
async def test_malformed_revision_path_returns_400(
    client: AsyncClient, revision: str,
) -> None:
    response = await client.get(f"/{revision}/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'{revision}' is not a valid revision"}


async def test_missing_revision_segment_returns_404(client: AsyncClient) -> None:
    """An empty revision segment is a *missing* revision, not a malformed one.

    ``//some-path`` carries no revision at all, so no revisioned route can ever
    answer it — even though ``/some-path`` is registered and ``garbage`` above
    is a 400. A malformed revision is a bad *value*; this is a missing one.
    """
    # An absolute URL: a relative "//some-path" would be normalized by httpx
    # into a network-path reference before it ever reaches the server.
    response = await client.get(f"{client.base_url}//some-path")
    assert response.status_code == 404


async def test_routing_still_works(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-other-path")
    assert response.status_code == 200
    assert response.json() == {
        "other_behavior": "2025-08-15", "requested_revision": "2025-08-15",
    }


async def test_method_disambiguation(client: AsyncClient) -> None:
    response = await client.post("/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "create 2025-08-15",
        "requested_revision": "2025-08-15",
    }


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
async def test_wrong_method_returns_405(client: AsyncClient, method: str) -> None:
    response = await client.request(method, "/2025-06-15/some-path")
    assert response.status_code == 405


async def test_wrong_method_on_fall_back_path_returns_405(client: AsyncClient) -> None:
    """A fall-back path with the wrong method is a 405, not a 404.

    This is because on 2025-07-15, there was no POST handler for /some-path.
    """
    response = await client.post("/2025-07-15/some-path")
    assert response.status_code == 405


@pytest.mark.parametrize("path", ["/", "/2025-06-15/", "/garbage/does-not-exist"])
async def test_unmatched_paths_return_404(client: AsyncClient, path: str) -> None:
    """Paths no handler exists for are 404, even with a malformed revision.

    A malformed revision is only a 400 when the rest of the path matches a
    registered endpoint; `/garbage/does-not-exist` matches nothing on any
    revision, so it is simply not found.
    """
    response = await client.get(path)
    assert response.status_code == 404


async def test_app_level_routes_still_work(client: AsyncClient) -> None:
    """FastAPI's own routes (/docs etc.) are unaffected by the revision router."""
    response = await client.get("/docs")
    assert response.status_code == 200


def test_openapi_schema_lists_registered_revisions() -> None:
    schema = app.openapi()
    assert sorted(schema["paths"]) == [
        "/2025-06-15/some-path",
        "/2025-08-15/some-other-path",
        "/2025-08-15/some-path",
    ]


async def test_websocket_connection_is_cleanly_rejected() -> None:
    """A non-HTTP scope — here, a websocket connection to a path that looks
    revisioned — must be delegated to ``APIRoute.matches``, which declines it.
    The route's own matching logic must never read HTTP-only scope keys like
    ``scope["method"]``. ``httpx`` can't open websockets, so this drives the
    ASGI app directly with a raw scope."""
    messages: list[Any] = []

    async def receive() -> dict[str, Any]:
        return {"type": "websocket.disconnect", "code": 1000}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope = {"type": "websocket", "path": "/2025-06-15/some-path"}
    await app(scope, receive, send)

    # No route matches a websocket, so Starlette closes the connection cleanly
    # instead of the route crashing on HTTP-only scope keys.
    assert messages == [{"type": "websocket.close", "code": 1000, "reason": ""}]

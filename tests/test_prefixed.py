"""Tests for including a :class:`~router.RevisionRouter` with a prefix:

    app.include_router(prefixed_router, prefix="/prefixed")

The routes below declare the same revisioned paths as the router in
:mod:`tests.test_basic`, but answer from a different place in the URL. Since a
:class:`~router.RevisionRouter` can't carry a construction-time ``prefix``
(that would push the revision out of the first segment), this is the
supported way to get revisioned routes under a prefix — and these endpoints
exist to prove the prefix is stripped before the revision is examined, and
put back before the handler runs.
"""

from collections.abc import AsyncIterator, Callable
from typing import Any

from fastapi import FastAPI
from httpx2 import AsyncClient
import pytest

from deps import ClientRevision
from router import RevisionRouter

# --- The app under test ---------------------------------------------------------

prefixed_router = RevisionRouter()


@prefixed_router.get("/2025-06-15/some-path")
async def get_prefixed_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-06-15",
    }


@prefixed_router.get("/2025-08-15/some-path")
async def get_prefixed_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-08-15",
    }


@prefixed_router.get("/2025-06-15/item/{item_id}")
async def get_prefixed_item_2025_06_15(
    item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-06-15",
    }


@prefixed_router.get("/2025-08-15/item/{item_id}")
async def get_prefixed_item_2025_08_15(
    item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-08-15",
    }


# A second, *unprefixed* router, so the isolation tests below can prove that
# identical paths on the two routers resolve independently. These handlers are
# copies of the ones in tests.test_basic; only the ones the isolation tests need.

unprefixed_router = RevisionRouter()


@unprefixed_router.get("/2025-06-15/some-path")
async def get_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-06-15"}


@unprefixed_router.get("/2025-08-15/some-other-path")
async def get_other_data(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "other_behavior": "2025-08-15"}


@unprefixed_router.get("/2025-06-15/files/{file_path:path}")
async def get_file_2025_06_15(
    file_path: str, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that itself contains a path"""
    return {
        "file_path": file_path,
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


app = FastAPI()
app.include_router(unprefixed_router)
app.include_router(prefixed_router, prefix="/prefixed")


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    """An ``AsyncClient`` bound to this module's app."""
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_prefixed_exact_match(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_prefixed_new_revision(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-08-15",
        "requested_revision": "2025-08-15",
    }


async def test_prefixed_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-07-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-06-15",
        "requested_revision": "2025-07-15",
    }


async def test_prefixed_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-05-15/some-path")
    assert response.status_code == 404


async def test_prefixed_malformed_revision_returns_400(client: AsyncClient) -> None:
    response = await client.get("/prefixed/garbage/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


async def test_prefixed_unknown_path_returns_404(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-06-15/does-not-exist")
    assert response.status_code == 404


async def test_prefixed_wrong_method_returns_405(client: AsyncClient) -> None:
    response = await client.post("/prefixed/2025-06-15/some-path")
    assert response.status_code == 405


async def test_unprefixed_router_does_not_answer_prefixed_paths(
    client: AsyncClient,
) -> None:
    """The unprefixed router's routes must not swallow prefixed requests."""
    response = await client.get("/prefixed/2025-06-15/some-other-path")
    assert response.status_code == 404


async def test_prefixed_router_does_not_answer_unprefixed_paths(
    client: AsyncClient,
) -> None:
    """Identical paths on the two routers resolve independently."""
    response = await client.get("/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_prefixed_router_does_not_answer_unprefixed_only_paths(
    client: AsyncClient,
) -> None:
    """A path that exists only on the prefixed router must 404 when requested
    without the prefix — the prefixed route itself must decline it."""
    response = await client.get("/2025-08-15/item/7")
    assert response.status_code == 404


async def test_prefixed_path_param_exact_match(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-08-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-08-15",
        "behavior": "prefixed-2025-08-15",
    }


async def test_prefixed_path_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-07-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-07-15",
        "behavior": "prefixed-2025-06-15",
    }


async def test_prefixed_path_param_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-05-15/item/7")
    assert response.status_code == 404


async def test_prefixed_path_param_does_not_reach_the_other_router(
    client: AsyncClient,
) -> None:
    """The unprefixed router's `/files/{file_path:path}` doesn't answer prefixed
    requests."""
    response = await client.get("/prefixed/2025-06-15/files/reports/q3.pdf")
    assert response.status_code == 404

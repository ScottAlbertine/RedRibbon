"""Tests for FastAPI path params on a :class:`~router.RevisionRouter`.

Paths on a RevisionRouter are matched against the *rest* of the request path,
so ordinary FastAPI path params — including `{...:path}` ones that swallow
slashes — have to keep working on top of the revision matching.
"""

from collections.abc import AsyncIterator, Callable
from typing import Any

from fastapi import FastAPI
from httpx2 import AsyncClient
import pytest

from deps import ClientRevision
from revision_constants import VALID_REVISION_STRS
from router import RevisionRouter

# --- The app under test ---------------------------------------------------------

app = FastAPI()
router = RevisionRouter(VALID_REVISION_STRS)


@router.get("/2025-06-15/item/{item_id}")
async def get_item_2025_06_15(item_id: int, revision: ClientRevision) -> dict[str, Any]:
    """A path param that FastAPI converts, on the older revision."""
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


@router.get("/2025-08-15/item/{new_item_id}")
async def get_item_2025_08_15(
    new_item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that FastAPI converts, on the newer revision, with a new name"""
    return {
        "item_id": new_item_id,
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


@router.get("/2025-06-15/files/{file_path:path}")
async def get_file_2025_06_15(
    file_path: str, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that itself contains a path"""
    return {
        "file_path": file_path,
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


@router.get("/2025-08-15/files/{file_path:path}")
async def get_file_2025_08_15(
    file_path: str, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that itself contains a path"""
    return {
        "file_path": file_path,
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_path_param_exact_match(client: AsyncClient) -> None:
    """The route's convertors run, so the handler receives an `int`, not a `str`."""
    response = await client.get("/2025-08-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }


async def test_path_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_path_param_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/2025-05-15/item/7")
    assert response.status_code == 404


async def test_path_param_validation_still_applies(client: AsyncClient) -> None:
    """A path param that doesn't fit its convertor is a 422, as usual."""
    response = await client.get("/2025-08-15/item/not-a-number")
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["path", "new_item_id"]


async def test_path_param_malformed_revision_returns_400(client: AsyncClient) -> None:
    response = await client.get("/garbage/item/7")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


async def test_path_param_wrong_method_returns_405(client: AsyncClient) -> None:
    response = await client.post("/2025-08-15/item/7")
    assert response.status_code == 405


async def test_path_param_route_does_not_swallow_extra_segments(
    client: AsyncClient,
) -> None:
    """`{item_id}` is a single segment; a deeper path is somebody else's problem."""
    response = await client.get("/2025-08-15/item/7/extra")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "path,expected",
    [
        ("/2025-06-15/files/report.pdf", "report.pdf"),
        ("/2025-08-15/files/reports/2025/q3.pdf", "reports/2025/q3.pdf"),
    ],
)
async def test_path_converter_param(
    client: AsyncClient, path: str, expected: str,
) -> None:
    """A `{...:path}` param keeps the slashes it swallows."""
    response = await client.get(path)
    assert response.status_code == 200
    assert response.json()["file_path"] == expected


async def test_path_converter_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/files/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "reports/q3.pdf",
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_path_converter_param_new_revision(client: AsyncClient) -> None:
    response = await client.get("/2025-09-15/files/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "reports/q3.pdf",
        "requested_revision": "2025-09-15",
        "behavior": "2025-08-15",
    }


async def test_path_param_value_that_looks_like_a_revision(client: AsyncClient) -> None:
    """Only the *first* segment is the revision; the rest is passed through verbatim,
    even when it contains something that looks like a revision of its own."""
    response = await client.get("/2025-08-15/files/2025-06-15/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "2025-06-15/reports/q3.pdf",
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }

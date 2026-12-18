"""Tests for declaration order on a :class:`~router.RevisionRouter`.

`/gadget`'s two revisions are registered newest-first, unlike the oldest-first
order used everywhere else in the test suite. Matching has to sort by revision
rather than rely on insertion order.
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


# Two revisions of the *same* endpoint, declared newest-first.
@router.get("/2025-08-15/gadget")
async def get_gadget_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


@router.get("/2025-06-15/gadget")
async def get_gadget_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_newest_first_declaration_hits_the_newest_revision(
    client: AsyncClient,
) -> None:
    response = await client.get("/2025-08-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }


async def test_newest_first_declaration_falls_back(client: AsyncClient) -> None:
    """The older revision is still reachable, despite having been declared last."""
    response = await client.get("/2025-07-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_newest_first_declaration_falls_forward(client: AsyncClient) -> None:
    """And a request past the newest declared revision still gets it."""
    response = await client.get("/2025-12-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-12-15",
        "behavior": "2025-08-15",
    }

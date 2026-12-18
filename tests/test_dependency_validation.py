"""Tests for breaking *dependency validation* changes between revisions.

The two endpoints below simulate the same URL evolving across a breaking change to
the validation logic of a FastAPI dependency: both revisions depend on a dependency
that checks the same query param, but the older dependency rejects one value and the
newer one rejects a different value. A rejection therefore proves that only the
selected dependency ran, and dependencies are isolated between revisions.

Both revisions also share a second dependency, on a different query param, whose
validation applies regardless of which revision answered. This proves that
dependencies can be shared between revisions.
"""

from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException
from httpx2 import AsyncClient
import pytest

from revision_constants import VALID_REVISION_STRS
from router import RevisionRouter


# --- The app under test ---------------------------------------------------------

def old_sort_param(sort: str) -> str:
    """The 2025-06-15 validation logic: rejects ``asc``."""
    if sort == "asc":
        raise HTTPException(400, detail="'asc' sorting is not supported")
    return sort


def new_sort_param(sort: str) -> str:
    """The 2025-08-15 validation logic: rejects ``desc``."""
    if sort == "desc":
        raise HTTPException(400, detail="'desc' sorting is not supported")
    return sort


def shared_locale_param(locale: str = "en-US") -> str:
    """Validation shared by both revisions: rejects the retired ``pt-BR``."""
    if locale == "pt-BR":
        raise HTTPException(400, detail="locale 'pt-BR' is not supported")
    return locale


OldSortParam = Annotated[str, Depends(old_sort_param)]
NewSortParam = Annotated[str, Depends(new_sort_param)]
Locale = Annotated[str, Depends(shared_locale_param)]

app = FastAPI()
router = RevisionRouter(VALID_REVISION_STRS)


@router.get("/2025-06-15/items")
async def list_items_2025_06_15(locale: Locale, sort: OldSortParam) -> dict[str, Any]:
    """This endpoint simulates a breaking dependency validation change."""
    return {"items": [], "sort": sort, "locale": locale}


@router.get("/2025-08-15/items")
async def list_items_2025_08_15(locale: Locale, sort: NewSortParam) -> dict[str, Any]:
    """This endpoint simulates a breaking dependency validation change."""
    return {"items": [], "sort": sort, "locale": locale}


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_old_revision_accepts_old_value(client: AsyncClient) -> None:
    """A fall-back request is validated against the dependency it was routed to."""
    response = await client.get("/2025-07-15/items?sort=desc")
    assert response.status_code == 200
    assert response.json() == {"items": [], "sort": "desc", "locale": "en-US"}


async def test_old_revision_rejects_new_value(client: AsyncClient) -> None:
    """The 2025-06-15 dependency rejects ``asc``, so the fall-back request fails."""
    response = await client.get("/2025-07-15/items?sort=asc")
    assert response.status_code == 400
    assert response.json() == {"detail": "'asc' sorting is not supported"}


async def test_new_revision_accepts_new_value(client: AsyncClient) -> None:
    """The 2025-08-15 dependency accepts ``asc``."""
    response = await client.get("/2025-08-15/items?sort=asc")
    assert response.status_code == 200
    assert response.json() == {"items": [], "sort": "asc", "locale": "en-US"}


async def test_new_revision_rejects_old_value(client: AsyncClient) -> None:
    """The 2025-08-15 dependency rejects ``desc``, so the request fails."""
    response = await client.get("/2025-08-15/items?sort=desc")
    assert response.status_code == 400
    assert response.json() == {"detail": "'desc' sorting is not supported"}


async def test_old_revision_accepts_shared_locale(client: AsyncClient) -> None:
    """The shared validation accepts ``en-US`` on the old revision."""
    response = await client.get("/2025-07-15/items?sort=desc&locale=en-US")
    assert response.status_code == 200
    assert response.json() == {"items": [], "sort": "desc", "locale": "en-US"}


async def test_old_revision_rejects_shared_bad_locale(client: AsyncClient) -> None:
    """The shared validation rejects ``pt-BR`` on the old revision."""
    response = await client.get("/2025-07-15/items?sort=desc&locale=pt-BR")
    assert response.status_code == 400
    assert response.json() == {"detail": "locale 'pt-BR' is not supported"}


async def test_new_revision_accepts_shared_locale(client: AsyncClient) -> None:
    """The shared validation accepts ``en-US`` on the new revision."""
    response = await client.get("/2025-08-15/items?sort=asc&locale=en-US")
    assert response.status_code == 200
    assert response.json() == {"items": [], "sort": "asc", "locale": "en-US"}


async def test_new_revision_rejects_shared_bad_locale(client: AsyncClient) -> None:
    """The shared validation rejects ``pt-BR`` on the new revision."""
    response = await client.get("/2025-08-15/items?sort=asc&locale=pt-BR")
    assert response.status_code == 400
    assert response.json() == {"detail": "locale 'pt-BR' is not supported"}

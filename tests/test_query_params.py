"""Tests for breaking *query param* changes between revisions.

The two endpoints below simulate the same URL evolving across a breaking
change to its query params: the older revision accepts one enum, the newer
one a different enum. A fall-back request is validated against the handler
it was routed to, so the enum values in play depend on which revision's
handler answered.
"""

from collections.abc import AsyncIterator, Callable
from enum import Enum
from typing import Any

from fastapi import FastAPI
from httpx2 import AsyncClient
import pytest

from revision_constants import VALID_REVISION_STRS
from router import RevisionRouter


# --- The app under test ---------------------------------------------------------

# Two enums, so a request can prove *which* revision's handler ran.


class OldEventType(Enum):
    IMPRESSION = "impression"
    CLICK = "click"
    CONVERSION = "conversion"


class EventType(Enum):
    VIEW = "view"
    TAP = "tap"
    BUY = "buy"


app = FastAPI()
router = RevisionRouter(VALID_REVISION_STRS)


@router.get("/2025-06-15/versioned-query-param")
async def get_data_from_query_params_2025_06_15(event: OldEventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


@router.get("/2025-08-15/versioned-query-param")
async def get_data_from_query_params_2025_08_15(event: EventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_fall_back_uses_old_query_param_enum(client: AsyncClient) -> None:
    """A fall-back request is validated against the handler it was routed to."""
    response = await client.get("/2025-07-15/versioned-query-param?event=impression")
    assert response.status_code == 200
    assert response.json() == {"event": "impression"}


async def test_fall_back_rejects_query_param_value_added_later(
    client: AsyncClient,
) -> None:
    """The 2025-06-15 handler doesn't know the new enum value, so it rejects it."""
    response = await client.get("/2025-07-15/versioned-query-param?event=view")
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'impression', 'click' or 'conversion'"},
                "input": "view",
                "loc": ["query", "event"],
                "msg": "Input should be 'impression', 'click' or 'conversion'",
                "type": "enum",
            },
        ],
    }


async def test_new_revision_uses_new_query_param_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler accepts the new enum value."""
    response = await client.get("/2025-09-15/versioned-query-param?event=view")
    assert response.status_code == 200
    assert response.json() == {"event": "view"}


async def test_new_revision_rejects_old_query_param_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler rejects the old enum value."""
    response = await client.get("/2025-09-15/versioned-query-param?event=impression")
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'view', 'tap' or 'buy'"},
                "input": "impression",
                "loc": ["query", "event"],
                "msg": "Input should be 'view', 'tap' or 'buy'",
                "type": "enum",
            },
        ],
    }

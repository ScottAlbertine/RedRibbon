"""Tests for breaking *header* changes between revisions.

The two endpoints below simulate the same URL evolving across a breaking
change to one of its headers: the older revision accepts one enum, the
newer one a different enum. A fall-back request is validated against the
handler it was routed to, so the enum values in play depend on which
revision's handler answered.
"""

from collections.abc import AsyncIterator, Callable
from enum import Enum
from typing import Any

from fastapi import FastAPI, Header
from httpx2 import AsyncClient
import pytest

from revision_constants import VALID_REVISION_STRS
from router import RevisionRouter


# --- The app under test ---------------------------------------------------------

# Two enums, so a request can prove *which* revision's handler ran.


class OldPlatform(Enum):
    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"


class Platform(Enum):
    WINDOWS = "windows"
    MACOS = "macos"
    IOS = "ios"
    ANDROID = "android"


app = FastAPI()
router = RevisionRouter(VALID_REVISION_STRS)


@router.get("/2025-06-15/versioned-header")
async def get_data_from_headers_2025_06_15(
    platform: OldPlatform = Header(),
) -> dict[str, Any]:
    """This endpoint simulates a breaking header change."""
    return {"platform": platform}


@router.get("/2025-08-15/versioned-header")
async def get_data_from_headers_2025_08_15(
    platform: Platform = Header(),
) -> dict[str, Any]:
    """This endpoint simulates a breaking header change."""
    return {"platform": platform}


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# --- Tests ------------------------------------------------------------------------


async def test_fall_back_uses_old_header_enum(client: AsyncClient) -> None:
    """A fall-back request is validated against the handler it was routed to."""
    response = await client.get(
        "/2025-07-15/versioned-header", headers={"platform": "desktop"}
    )
    assert response.status_code == 200
    assert response.json() == {"platform": "desktop"}


async def test_fall_back_rejects_header_value_added_later(
    client: AsyncClient,
) -> None:
    """The 2025-06-15 handler doesn't know the new enum value, so it rejects it."""
    response = await client.get(
        "/2025-07-15/versioned-header", headers={"platform": "ios"}
    )
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'desktop', 'mobile' or 'tablet'"},
                "input": "ios",
                "loc": ["header", "platform"],
                "msg": "Input should be 'desktop', 'mobile' or 'tablet'",
                "type": "enum",
            },
        ],
    }


async def test_new_revision_uses_new_header_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler accepts the new enum value."""
    response = await client.get(
        "/2025-09-15/versioned-header", headers={"platform": "ios"}
    )
    assert response.status_code == 200
    assert response.json() == {"platform": "ios"}


async def test_new_revision_rejects_old_header_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler rejects the old enum value."""
    response = await client.get(
        "/2025-09-15/versioned-header", headers={"platform": "desktop"}
    )
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'windows', 'macos', 'ios' or 'android'"},
                "input": "desktop",
                "loc": ["header", "platform"],
                "msg": "Input should be 'windows', 'macos', 'ios' or 'android'",
                "type": "enum",
            },
        ],
    }
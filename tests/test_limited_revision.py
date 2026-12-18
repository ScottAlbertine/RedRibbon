"""Tests for the optional :func:`~deps.LimitedRevision` dependency, which
limits requests to a deployment's list of known revisions.

Two apps are built: one whose router opts in via ``dependencies``, and one
that doesn't — proving the feature is opt-in. Malformed revision segments are
a routing-level concern and stay a 400 regardless of the dependency.
"""

from collections.abc import AsyncIterator, Callable
from datetime import date
from typing import Any

from fastapi import FastAPI
from httpx2 import AsyncClient
import pytest

from deps import ClientRevision, LimitedRevision
from exceptions import InvalidRevision
from revision import Revision
from router import RevisionRouter

#: The list of valid revisions this module's routers are built with: the
#: dates handlers are registered on, plus the extra valid dates clients
#: request that have no handler of their own (the fall-back case). Dates the
#: tests deliberately exercise as *invalid* — e.g. ``2025-06-16``,
#: ``2025-13-45`` — are not here.
VALID_REVISION_STRS = [
    "2024-01-15",
    "2024-04-15",
    "2024-07-15",
    "2024-10-15",
    "2025-01-15",
    "2025-02-15",
    "2025-03-15",
    "2025-04-15",
    "2025-05-15",
    "2025-06-15",
    "2025-07-15",
    "2025-08-15",
    "2025-09-15",
    "2025-10-15",
    "2025-11-15",
    "2025-12-15",
]

# --- The app under test: the router opts in -----------------------------------

limited_router = RevisionRouter(
    dependencies=[LimitedRevision(VALID_REVISION_STRS)],
)


@limited_router.get("/2025-06-15/some-path")
async def get_limited_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "behavior": "2025-06-15",
        "requested_revision": revision.revision.isoformat(),
    }


@limited_router.get("/2025-08-15/some-path")
async def get_limited_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "behavior": "2025-08-15",
        "requested_revision": revision.revision.isoformat(),
    }


@limited_router.get("/2025-06-15/other-path")
async def get_limited_other(revision: ClientRevision) -> dict[str, Any]:
    return {"behavior": "other", "requested_revision": revision.revision.isoformat()}


limited_app = FastAPI()
limited_app.include_router(limited_router)


# --- The app under test: the router does not opt in ----------------------------

open_router = RevisionRouter()


@open_router.get("/2025-06-15/some-path")
async def get_open_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "behavior": "2025-06-15",
        "requested_revision": revision.revision.isoformat(),
    }


@open_router.get("/2025-08-15/some-path")
async def get_open_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "behavior": "2025-08-15",
        "requested_revision": revision.revision.isoformat(),
    }


open_app = FastAPI()
open_app.include_router(open_router)


@pytest.fixture
async def limited_client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(limited_app) as client:
        yield client


@pytest.fixture
async def open_client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(open_app) as client:
        yield client


# --- Tests: with the dependency ------------------------------------------------


async def test_listed_exact_match(limited_client: AsyncClient) -> None:
    response = await limited_client.get("/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15", "requested_revision": "2025-06-15",
    }


async def test_listed_fall_back(limited_client: AsyncClient) -> None:
    """A date with no handler of its own is fine as long as it's in the list."""
    response = await limited_client.get("/2025-07-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15", "requested_revision": "2025-07-15",
    }


async def test_no_fuzzy_revisions(limited_client: AsyncClient) -> None:
    """A date with no handler of its own is not fuzzy-matched: ``2025-06-16``
    isn't in the list, so it's a 400 — even though a handler would have
    answered it by fall-back."""
    response = await limited_client.get("/2025-06-16/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'2025-06-16' is not a valid revision"}


async def test_unlisted_date_after_every_handler_is_rejected(
    limited_client: AsyncClient,
) -> None:
    response = await limited_client.get("/2026-01-01/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'2026-01-01' is not a valid revision"}


async def test_unlisted_date_before_every_handler_is_404(
    limited_client: AsyncClient,
) -> None:
    """The dependency only runs on requests that were actually routed: a date
    older than every handler never reaches a handler, so it's a plain 404."""
    response = await limited_client.get("/2025-05-16/some-path")
    assert response.status_code == 404


async def test_dependency_applies_to_every_route(limited_client: AsyncClient) -> None:
    """The router-level dependency runs on all of the router's routes, not
    just the first."""
    response = await limited_client.get("/2025-06-16/other-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'2025-06-16' is not a valid revision"}


async def test_unmatched_path_is_still_404(limited_client: AsyncClient) -> None:
    response = await limited_client.get("/2025-06-16/does-not-exist")
    assert response.status_code == 404


async def test_malformed_revision_is_still_400(limited_client: AsyncClient) -> None:
    """Malformed revisions are a routing-level concern, independent of the
    dependency."""
    response = await limited_client.get("/garbage/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


# --- Tests: without the dependency (the feature is opt-in) ---------------------


async def test_unlisted_revision_falls_back_without_the_dependency(
    open_client: AsyncClient,
) -> None:
    """Without the dependency, any well-formed date is routable — including
    one that isn't in any declared list."""
    response = await open_client.get("/2025-06-16/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15", "requested_revision": "2025-06-16",
    }


async def test_malformed_revision_is_still_400_without_the_dependency(
    open_client: AsyncClient,
) -> None:
    response = await open_client.get("/garbage/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


# --- Tests: the factory itself --------------------------------------------------


def test_factory_accepts_dates_and_revision_objects() -> None:
    """The list isn't limited to strings: ``date`` objects and
    :class:`~revision.Revision` objects are accepted too — running the
    dependency recognizes a revision built from them, and rejects one
    outside the list."""
    get_limited_revision = LimitedRevision(
        ["2025-06-15", date(2025, 8, 15), Revision("2025-10-15")],
    ).dependency
    assert get_limited_revision is not None
    assert get_limited_revision(Revision("2025-06-15")) == Revision("2025-06-15")
    assert get_limited_revision(Revision("2025-08-15")) == Revision("2025-08-15")
    assert get_limited_revision(Revision("2025-10-15")) == Revision("2025-10-15")
    with pytest.raises(InvalidRevision) as exc_info:
        get_limited_revision(Revision("2025-06-16"))
    assert exc_info.value.detail == "'2025-06-16' is not a valid revision"


def test_malformed_revision_in_the_list_fails_at_construction() -> None:
    """A bad revision in the list fails where the dependency is built, not at
    request time."""
    with pytest.raises(InvalidRevision):
        LimitedRevision([*VALID_REVISION_STRS, "garbage"])

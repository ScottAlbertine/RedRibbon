from datetime import date

from fastapi import APIRouter
import pytest

from exceptions import InvalidRevision
from revision import Revision
from revision_constants import VALID_REVISION_STRS
from router import RevisionRouter


async def handler() -> dict[str, str]:
    return {}


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/",
        "/some-path",  # no revision at all
        "/garbage/some-path",  # first segment isn't a date
        "/2025-13-45/some-path",  # not even a valid date
    ],
)
def test_routes_must_be_revisioned(path: str) -> None:
    """Registering a route without a known revision fails at boot, not at request
    time."""
    router = RevisionRouter(VALID_REVISION_STRS)
    with pytest.raises(ValueError) as exc_info:
        router.add_api_route(path, handler)
    assert exc_info.value.args == (
        f"Route path '{path}' must start with a revision date (e.g. "
        f"'/2025-06-15/some-path'), but its first segment is not a valid revision.",
    )


def test_routes_must_have_valid_revisions() -> None:
    """Registering a route with a revision the router wasn't constructed with
    fails at boot, not at request time."""
    router = RevisionRouter(VALID_REVISION_STRS)
    with pytest.raises(ValueError) as exc_info:
        router.add_api_route("/2025-06-16/some-path", handler)
    assert exc_info.value.args == (
        "Route path '/2025-06-16/some-path' starts with '2025-06-16', which is a "
        "valid date but not one of the revisions this router was constructed with.",
    )


def test_valid_revision_route_registers_fine() -> None:
    router = RevisionRouter(VALID_REVISION_STRS)
    router.add_api_route("/2025-06-15/some-path", handler)
    assert len(router.routes) == 1


def test_a_revision_router_cannot_include_a_router() -> None:
    router = RevisionRouter(VALID_REVISION_STRS)
    router.add_api_route("/2025-06-15/some-path", handler)

    with pytest.raises(ValueError) as exc_info:
        router.include_router(APIRouter())

    assert exc_info.value.args == (
        "A RevisionRouter cannot include another router, conceptually.",
    )
    assert len(router.routes) == 1


@pytest.mark.parametrize("prefix", ["/prefixed", "/a/b"])
def test_no_prefix_on_revision_router(prefix: str) -> None:
    """A construction-time prefix would displace the revision from segment 0.

    ``APIRouter`` folds its ``prefix`` into each route's path before
    :class:`~route.RevisionAPIRoute` is instantiated, which would leave the
    revision in the second segment. Reject it at construction with a message
    that points at the supported alternative, rather than letting the user hit
    a confusing "must start with a revision date" error on their first route.
    """
    with pytest.raises(ValueError, match=r"include_router\(\)"):
        RevisionRouter(VALID_REVISION_STRS, prefix=prefix)


def test_a_revision_router_with_no_prefix_is_unaffected() -> None:
    """The default, and an explicitly empty prefix, both still construct."""
    assert RevisionRouter(VALID_REVISION_STRS).revision_map is not None
    assert RevisionRouter(VALID_REVISION_STRS, prefix="").revision_map is not None


def test_valid_revisions_is_required() -> None:
    """The list of valid revisions has no default: a real deployment must
    declare its own."""
    with pytest.raises(TypeError):
        RevisionRouter()


def test_malformed_revision_in_the_list_fails_at_construction() -> None:
    """A bad revision in the constructor list fails at boot, not at request
    time."""
    with pytest.raises(InvalidRevision):
        RevisionRouter([*VALID_REVISION_STRS, "garbage"])


def test_valid_revisions_accepts_dates_and_revision_objects() -> None:
    """The list isn't limited to strings: ``date`` objects and
    :class:`~revision.Revision` objects are accepted too, and duplicates are
    collapsed."""
    router = RevisionRouter(
        ["2025-06-15", date(2025, 8, 15), Revision("2025-08-15")],
    )
    assert router.valid_revisions == frozenset([
        Revision("2025-06-15"), Revision("2025-08-15"),
    ])

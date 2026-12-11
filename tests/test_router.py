from fastapi import APIRouter
import pytest

from router import RevisionRouter


async def handler() -> dict[str, str]:
    return {}


@pytest.mark.parametrize(
    "path",
    [
        "/some-path",  # no revision at all
        "/garbage/some-path",  # first segment isn't a date
        "/2025-13-45/some-path",  # not even a valid date
    ],
)
def test_routes_must_be_revisioned(path: str) -> None:
    """Registering a route without a known revision fails at boot, not at request
    time."""
    router = RevisionRouter()
    with pytest.raises(ValueError) as exc_info:
        router.add_api_route(path, handler)
    first_segment = path.strip("/").split("/")[0]
    assert exc_info.value.args == (
        f"Route path '{path}' must start with a revision date (e.g. "
        f"'/2025-06-15/some-path'), but its first segment is '{first_segment}', "
        "which is not a valid revision.",
    )


def test_routes_must_have_valid_revisions() -> None:
    """Registering a route without a known revision fails at boot, not at request
    time."""
    router = RevisionRouter()
    with pytest.raises(ValueError) as exc_info:
        router.add_api_route("/2025-06-16/some-path", handler)
    assert exc_info.value.args == (
        "Route path '/2025-06-16/some-path' starts with '2025-06-16', which is a "
        "valid date but not one of the known revisions (see revision.VALID_REVISIONS).",
    )


def test_valid_revision_route_registers_fine() -> None:
    router = RevisionRouter()
    router.add_api_route("/2025-06-15/some-path", handler)
    assert len(router.routes) == 1


def test_a_revision_router_cannot_include_a_router() -> None:
    router = RevisionRouter()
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
        RevisionRouter(prefix=prefix)


def test_a_revision_router_with_no_prefix_is_unaffected() -> None:
    """The default, and an explicitly empty prefix, both still construct."""
    assert RevisionRouter().revision_map is not None
    assert RevisionRouter(prefix="").revision_map is not None

import pytest

from revision import Revision as R
from revision_map import RevisionMap, split_revision


@pytest.fixture
def map_with_param_routes() -> RevisionMap:
    """A map with two revisions of a converted param, a `{...:path}` param, and a
    plain path."""
    revision_map = RevisionMap()
    revision_map.register("/2025-06-15/item/{item_id}")
    revision_map.register("/2025-08-15/item/{item_id}")
    revision_map.register("/2025-06-15/files/{file_path:path}")
    revision_map.register("/2025-06-15/some-path")
    return revision_map


def test_split_revision():
    assert split_revision("/2025-06-15/some-path") == ("2025-06-15", "/some-path")
    assert split_revision("/2025-06-15/item/{item_id}") == (
        "2025-06-15",
        "/item/{item_id}",
    )
    assert split_revision("/2025-06-15/files/{file_path:path}") == (
        "2025-06-15",
        "/files/{file_path:path}",
    )
    assert split_revision("/2025-06-15") == ("2025-06-15", "/")
    # nothing but a root: there is no revision segment to speak of
    assert split_revision("/") == ("", "/")
    assert split_revision("") == ("", "/")


def test_endpoints_are_keyed_by_their_declared_rest_path(
    map_with_param_routes: RevisionMap,
):
    assert map_with_param_routes.revisions_by_path == {
        "/item/{item_id}": [R("2025-06-15"), R("2025-08-15")],
        "/files/{file_path:path}": [R("2025-06-15")],
        "/some-path": [R("2025-06-15")],
    }


def test_match_finds_the_most_recent_past_revision(map_with_param_routes: RevisionMap):
    assert map_with_param_routes.match(R("2025-07-15"), "/item/{item_id}") == R(
        "2025-06-15",
    )
    assert map_with_param_routes.match(R("2025-08-15"), "/item/{item_id}") == R(
        "2025-08-15",
    )
    assert map_with_param_routes.match(R("2025-08-16"), "/item/{item_id}") == R(
        "2025-08-15",
    )


def test_path_converters_are_part_of_the_endpoint_identity():
    """``/item/{item_id}`` and ``/item/{item_id:int}`` are different endpoints as far
    as the map is concerned."""
    revision_map = RevisionMap()
    revision_map.register("/2025-06-15/item/{item_id}")
    revision_map.register("/2025-08-15/item/{item_id:int}")

    assert revision_map.match(R("2025-09-15"), "/item/{item_id}") == R("2025-06-15")
    assert revision_map.match(R("2025-09-15"), "/item/{item_id:int}") == R("2025-08-15")
    with pytest.raises(KeyError):
        revision_map.match(R("2025-09-15"), "/item/{item_id:str}")


def test_registration_order_does_not_matter():
    """Revisions can be declared newest-first."""
    revision_map = RevisionMap()
    revision_map.register("/2025-08-15/some-path")
    revision_map.register("/2025-06-15/some-path")

    assert revision_map.match(R("2025-07-15"), "/some-path") == R("2025-06-15")
    assert revision_map.match(R("2025-08-15"), "/some-path") == R("2025-08-15")


def test_a_route_that_changes_shape_between_revisions_is_two_endpoints():
    """Each rest path keeps its own revision list, so an endpoint that grows a path
    param in a later revision doesn't drag the older one along with it."""
    revision_map = RevisionMap()
    revision_map.register("/2025-06-15/item")
    revision_map.register("/2025-08-15/item/{item_id}")

    assert revision_map.match(R("2025-09-15"), "/item") == R("2025-06-15")
    assert revision_map.match(R("2025-09-15"), "/item/{item_id}") == R("2025-08-15")

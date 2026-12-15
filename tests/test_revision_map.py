from revision import Revision
from revision_map import RevisionMap, normalize_rest_path


def test_normalize_rest_path_strips_param_names():
    assert normalize_rest_path("/item/{item_id}") == "/item/{}"
    assert normalize_rest_path("/item/{new_item_id}") == "/item/{}"
    # multiple params, and params alongside literal segments
    assert normalize_rest_path("/a/{x}/b/{y}") == "/a/{}/b/{}"


def test_normalize_rest_path_keeps_converters():
    """A different converter is a different match pattern, so it's kept."""
    assert normalize_rest_path("/files/{file_path:path}") == "/files/{:path}"
    assert normalize_rest_path("/files/{f:uuid}") == "/files/{:uuid}"
    # ...and a param with and without a converter are different endpoints
    assert normalize_rest_path("/item/{item_id}") != normalize_rest_path(
        "/item/{item_id:path}",
    )


def test_normalize_rest_path_leaves_literal_paths_alone():
    assert normalize_rest_path("/some-path") == "/some-path"
    assert normalize_rest_path("/") == "/"


def test_revisions_that_renamed_a_path_param_are_one_endpoint():
    """Two revisions of the same endpoint whose only change is a path param
    rename must be indexed together in the RevisionMap."""
    revision_map = RevisionMap()
    revision_map.register("/2025-06-15/item/{item_id}")
    revision_map.register("/2025-08-15/item/{new_item_id}")

    # one endpoint, both revisions — no matter what gets asked for
    assert revision_map.match(Revision("2025-06-15"), "/item/{}") == Revision(
        "2025-06-15",
    )
    assert revision_map.match(Revision("2025-08-15"), "/item/{}") == Revision(
        "2025-08-15",
    )
    assert len(revision_map.revisions_by_path) == 1

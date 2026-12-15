from utils import split_revision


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
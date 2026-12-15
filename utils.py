"""Utility functions."""

# TODO: probably add checking for bad paths, and raise a MissingRevision exception (
#  which does not automatically have its own HTTP code) in those cases. This way,
#  we can skip the separate guards that are in front of some usages of this code.
def split_revision(path: str) -> tuple[str, str]:
    """Split a path into its leading revision segment and the rest of the path.

    ``"/2025-06-15/item/{item_id}"`` becomes ``("2025-06-15", "/item/{item_id}")``.

    The rest always keeps its leading ``/``, and is ``"/"`` for a path that is
    nothing but a revision. This is the one place that knows how a RedRibbon
    path is taken apart, so that the key :class:`~revision_map.RevisionMap`
    registers a route under is always computed the same way as the one it is
    looked up by.
    """
    segments = path.split("/")[1:]
    revision_str = segments[0] if segments else ""
    return revision_str, "/" + "/".join(segments[1:])
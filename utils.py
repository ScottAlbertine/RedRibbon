"""Utility functions."""
from exceptions import MissingRevision


def split_revision(path: str) -> tuple[str, str]:
    """Split a path into its leading revision segment and the rest of the path.

    ``"/2025-06-15/item/{item_id}"`` becomes ``("2025-06-15", "/item/{item_id}")``.

    The rest always keeps its leading ``/``, and is ``"/"`` for a path that is
    nothing but a revision. This is the one place that knows how a RedRibbon
    path is taken apart, so that the key :class:`~revision_map.RevisionMap`
    registers a route under is always computed the same way as the one it is
    looked up by.

    Raises :class:`~exceptions.MissingRevision` if ``path`` has no revision
    segment — i.e. it is empty, or is nothing but (one or more) ``/``. Note
    that this says nothing about whether the segment that *is* there is a valid
    revision; that is :class:`~revision.Revision`'s job.
    """
    revision_str, _, rest = path.removeprefix("/").partition("/")
    if not revision_str:
        raise MissingRevision(path)
    return revision_str, "/" + rest

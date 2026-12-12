from revision import Revision


# TODO: probably add checking for bad paths, and raise a MissingRevision exception (
#  which does not automatically have its own HTTP code) in those cases. This way,
#  we can skip the separate guards that are in front of some usages of this code.
def split_revision(path: str) -> tuple[str, str]:
    """Split a path into its leading revision segment and the rest of the path.

    ``"/2025-06-15/item/{item_id}"`` becomes ``("2025-06-15", "/item/{item_id}")``.

    The rest always keeps its leading ``/``, and is ``"/"`` for a path that is
    nothing but a revision. This is the one place that knows how a RedRibbon
    path is taken apart, so that the key :class:`RevisionMap` registers a route
    under is always computed the same way as the one it is looked up by.
    """
    segments = path.split("/")[1:]
    revision_str = segments[0] if segments else ""
    return revision_str, "/" + "/".join(segments[1:])


class RevisionMap:
    """A map of all the endpoints and their revisions, for a given
    :class:`~fastapi.APIRouter`.

    Endpoints are identified by their *rest path* — the declared path minus the
    leading revision segment, e.g. ``/item/{item_id}`` for the route declared at
    ``/2025-06-15/item/{item_id}``. Note that this is the path **as declared**,
    with its path params still in place: it is a template, not the path a
    client actually requested. ``/item/7`` and ``/item/{item_id}`` are not the
    same endpoint here, and only the template is a key in this map.
    """

    def __init__(self):
        # If you ever end up with 100+ revisions of the same endpoint, the list could be
        # replaced with a data structure that uses something like radix sort on
        # year/month/day to very quickly find the match.
        # That said, if you ever end up with 100+ revisions of the same endpoint,
        # may god have mercy on your soul.
        self.revisions_by_path: dict[str, list[Revision]] = {}

    def register(self, path: str) -> None:
        """Register a given declared revision for the given remaining path."""
        revision_str, rest = split_revision(path)
        self.revisions_by_path.setdefault(rest, []).append(Revision(revision_str))

    def match(self, requested: Revision, rest_path: str) -> Revision:
        """Find the most recent past revision that's been registered for the given
        rest of the path.

        Args:
            requested: the revision the client asked for.
            rest_path: the *declared* rest of the path, as handed to
                :meth:`register` — not the concrete path the client requested.

        Raises:
            KeyError: if no revision was ever registered for *rest_path*.
        """
        revisions = self.revisions_by_path[rest_path]
        return max(revision for revision in revisions if revision <= requested)

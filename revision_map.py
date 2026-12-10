from revision import Revision


class RevisionMap:
    """A map of all the endpoints and their revisions, for a given
    :class:`~fastapi.APIRouter`"""

    def __init__(self):
        # If you ever end up with 100+ revisions of the same endpoint, the list could be
        # replaced with a data structure that uses something like radix sort on
        # year/month/day to very quickly find the match.
        # That said, if you ever end up with 100+ revisions of the same endpoint,
        # may god have mercy on your soul.
        self.revisions_by_path: dict[str, list[Revision]] = {}

    def register(self, path: str) -> None:
        """Register a given declared revision for the given remaining path."""
        segments = path.split("/")[1:]
        revision = Revision(segments[0])
        rest = "/" + "/".join(segments[1:])
        self.revisions_by_path.setdefault(rest, []).append(revision)

    def match(self, requested: Revision, rest: str) -> Revision:
        """Find the most recent past revision that's been registered for the given
        rest of the path."""
        revisions = self.revisions_by_path[rest]
        # TODO: handle the default case
        return max(revision for revision in revisions if revision <= requested)

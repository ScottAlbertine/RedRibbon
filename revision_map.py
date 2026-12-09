from revision import Revision


class RevisionMap:
    """A map of all the endpoints and their revisions, for a given
    :class:`~fastapi.APIRouter`"""

    def __init__(self):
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
        # TODO: this can probably be even more optimized, for now, just a simple list
        #  check works
        # TODO: handle the default case
        return max(revision for revision in revisions if revision <= requested)

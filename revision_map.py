import re

from revision import Revision
from utils import split_revision

#: A Starlette-style path parameter: ``{name}`` or ``{name:converter}``.
_PARAM_PATTERN = re.compile(r"\{([a-zA-Z_]\w*)(:[a-zA-Z_]\w*)?\}")


def normalize_rest_path(rest: str) -> str:
    """Strip path param *names* from a declared rest path, keeping param types.

    ``"/item/{item_id}"`` and ``"/item/{new_item_id}"`` both become ``"/item/{}``,
    so two revisions of the same endpoint that renamed a path param are keyed
    identically. The converter, when present, is kept (``"/files/{x:path}"`` →
    ``"/files/{:path}"``), because a different converter means a different match
    pattern, and therefore a different endpoint.

    Like :func:`split_revision`, this is the single place that defines how an
    endpoint's map key is derived, so the key a route is registered under is
    always the same one its sibling revisions are looked up by.
    """
    return _PARAM_PATTERN.sub(
        lambda match: "{%s}" % (match.group(2) or ""), rest,
    )


class RevisionMap:
    """A map of all the endpoints and their revisions, for a given
    :class:`~fastapi.APIRouter`.

    Endpoints are identified by their *rest path* — the declared path minus the
    leading revision segment, e.g. ``/item/{item_id}`` for the route declared at
    ``/2025-06-15/item/{item_id}`` — with path param names normalized away (see
    :func:`normalize_rest_path`), so ``/item/{item_id}`` and ``/item/{new_item_id}``
    are the same endpoint. Note that this is the path **as declared**: it is a
    template, not the path a client actually requested. ``/item/7`` and
    ``/item/{item_id}`` are not the same endpoint here, and only the template is
    a key in this map.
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
        key = normalize_rest_path(rest)
        self.revisions_by_path.setdefault(key, []).append(Revision(revision_str))

    def match(self, requested: Revision, rest_path: str) -> Revision:
        """Find the most recent past revision that's been registered for the given
        rest of the path.

        Args:
            requested: the revision the client asked for.
            rest_path: the route's *declared* rest of the path, run through
                :func:`normalize_rest_path` first — not the concrete path the
                client requested.

        Raises:
            KeyError: if no revision was ever registered for *rest_path*.
        """
        revisions = self.revisions_by_path[rest_path]
        return max(revision for revision in revisions if revision <= requested)

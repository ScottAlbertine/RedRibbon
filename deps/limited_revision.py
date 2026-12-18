"""An optional dependency that limits requests to a list of known revisions.

The revision parsing in :mod:`revision` only checks that a value *is* a date.
This dependency goes further and checks that the revision the client requested
is one the deployment has declared — and it is opt-in: nothing enforces it
unless you build it and put it on a router or an endpoint.
"""

from collections.abc import Iterable
from datetime import date

from fastapi.params import Depends

from deps.client_revision import ClientRevision
from exceptions import InvalidRevision
from revision import Revision


def LimitedRevision(revisions: Iterable[str | date | Revision]) -> Depends:
    """Build a dependency that rejects requests for revisions outside ``revisions``.

    The dependency depends on :class:`~deps.ClientRevision` — the revision
    requested in the path — and answers it with a ``400``
    (:class:`~exceptions.InvalidRevision`) if the requested revision is not
    one of ``revisions``. The list accepts ISO date strings, ``date`` objects,
    or :class:`~revision.Revision` objects; a malformed entry fails here, at
    construction time, not at request time.

    Insert the result into the ``dependencies`` of any router (or route) to
    enforce the list on every request it answers::

        router = RevisionRouter(
            dependencies=[LimitedRevision(["2025-06-15", "2025-08-15"])],
        )
    """
    valid = frozenset(Revision(r) for r in revisions)

    def get_limited_revision(revision: ClientRevision) -> Revision:
        if revision not in valid:
            raise InvalidRevision(revision.revision.isoformat())
        return revision

    return Depends(get_limited_revision)

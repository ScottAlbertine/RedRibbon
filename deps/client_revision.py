from typing import Annotated

from fastapi import Depends, HTTPException, Header

from exceptions import InvalidRevision
from revision import Revision

VALID_REVISION_STRS = [
    "2024-01-15",
    "2024-04-15",
    "2024-07-15",
    "2024-10-15",
    "2025-01-15",
    "2025-02-15",
    "2025-03-15",
    "2025-04-15",
    "2025-05-15",
    "2025-06-15",
    "2025-07-15",
    "2025-08-15",
    "2025-09-15",
    "2025-10-15",
    "2025-11-15",
    "2025-12-15",
]

VALID_REVISIONS = {Revision(s) for s in VALID_REVISION_STRS}


def ClientRevision(
    minimum: str | None = None, maximum: str | None = None,
) -> Annotated[type[Revision], Depends]:
    """Build a dependency that injects the client's ``revision`` header.

    Args:
        minimum: Oldest revision the endpoint accepts, or ``None`` for no lower
            bound.
        maximum: Newest revision the endpoint accepts, or ``None`` for no upper
            bound.

    Returns:
        An annotation suitable as an endpoint parameter type hint, which
        resolves to the parsed :class:`~revision.Revision`::

            @app.get("/some-path")
            async def get_data(revision: ClientRevision("2025-06-15")) -> dict:
                ...
    """
    minimum_rev = Revision(minimum) if minimum else None
    maximum_rev = Revision(maximum) if maximum else None

    def _parse_revision_header(revision: str = Header()) -> Revision:
        rev = Revision(revision)
        if rev not in VALID_REVISIONS:
            raise InvalidRevision(revision)
        if minimum_rev and rev < minimum_rev:
            raise HTTPException(status_code=404)
        if maximum_rev and rev > maximum_rev:
            raise HTTPException(status_code=404)
        return rev

    return Annotated[Revision, Depends(_parse_revision_header)]

from typing import Any

from fastapi import HTTPException


class InvalidRevision(HTTPException):
    """Raised when a value cannot be interpreted as a revision.

    Subclasses :class:`~fastapi.HTTPException` with a ``400`` status code so
    that an unparseable revision is answered as a bad request without every
    raise site needing to be wrapped in a ``try``/``except``.
    """

    def __init__(self, revision: Any = None) -> None:
        super().__init__(
            status_code=400,
            detail=f"{revision!r} is not a valid revision",
        )


class MissingRevision(Exception):
    """Raised when a path has no revision segment at all.

    Unlike :class:`InvalidRevision`, this deliberately carries no HTTP status
    code: a path without a revision is not necessarily a bad request, it just
    means no revisioned route can answer it. Each raise site decides what that
    means.
    """

    def __init__(self, path: str) -> None:
        super().__init__(f"{path!r} does not start with a revision segment")
        self.path = path

from typing import Any

from fastapi import HTTPException


class InvalidRevision(HTTPException):
    """Raised when a value cannot be interpreted as a revision.

    Subclasses :class:`~fastapi.HTTPException` with a ``400`` status code so
    that an unparseable revision is answered as a bad request without every
    raise site needing to be wrapped in a ``try``/``except``.
    """

    def __init__(self, revision: Any = None) -> None:
        super().__init__(status_code=400, detail=f"{revision!r} is not a valid revision")
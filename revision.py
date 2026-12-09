from datetime import date, datetime
from functools import total_ordering
from typing import Any

from exceptions import InvalidRevision


def _as_date(revision: Any) -> date | None:
    """Coerce anything that looks remotely like a revision, to a :class:`datetime.date`.

    Accepts an ISO-formatted string, a ``date`` (or ``datetime``), or another
    :class:`Revision`, which is unwrapped so that ``revision.revision`` is
    always a ``date``.

    Returns:
        The equivalent ``date``, or ``None`` if *revision* is not a value that
        can be interpreted as a date.
    """
    if isinstance(revision, Revision):
        return revision.revision
    # ``datetime`` is a ``date`` subclass, but a naive ``datetime`` cannot be
    # ordered against a ``date``, so drop the time component to keep
    # ``revision.revision`` a plain ``date``.
    if isinstance(revision, datetime):
        return revision.date()
    if isinstance(revision, date):
        return revision
    if isinstance(revision, str):
        try:
            return date.fromisoformat(revision)
        except ValueError:
            return None
    return None


@total_ordering
class Revision:

    def __init__(self, revision: str | date | Revision):
        rev_date = _as_date(revision)
        if rev_date is None:
            raise InvalidRevision(revision)
        self.revision: date = rev_date

    def __lt__(self, other) -> bool:
        other_date = _as_date(other)
        if other_date is None:
            return NotImplemented
        return self.revision < other_date

    def __eq__(self, other) -> bool:
        other_date = _as_date(other)
        if other_date is None:
            return False
        return self.revision == other_date

    def __hash__(self) -> int:
        return hash(self.revision)


# Temporary hardcoded placeholder for easy testing, eventually this will be passed in by users of the RedRibbon library.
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

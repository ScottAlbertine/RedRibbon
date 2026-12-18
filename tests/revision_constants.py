"""Constants shared across the test modules.

Named so it can't collide with the top-level ``constants`` module that
:mod:`route` imports — both would otherwise claim the ``constants`` name in
``sys.modules``.
"""

#: The single list of valid revisions every test module's
#: :class:`~router.RevisionRouter` is constructed with. All the tests were
#: written against this one set: the dates handlers are registered on, plus
#: the extra valid dates clients request that have no handler of their own
#: (the fall-back and no-fall-forward cases). Dates the tests deliberately
#: exercise as *invalid* — e.g. ``2025-06-16``, ``2025-13-45`` — are not here.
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

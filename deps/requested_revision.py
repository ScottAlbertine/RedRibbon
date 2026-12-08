"""FastAPI dependency for accessing the caller-requested API revision.

Clients declare which revision of the API they want via the ``revision``
request header (e.g. ``revision: 2025-06-15``). Route handlers annotate
their parameter with :data:`RequestedRevision` to receive the value::

    @app.get("/some-path")
    async def get_data(revision: RequestedRevision) -> dict[str, Any]:
        ...
"""

from functools import total_ordering

from fastapi import Header

from .decorators import depends


@depends
@total_ordering
class RequestedRevision:

    def __init__(self, revision: str = Header()):
        self.revision = revision

    def __lt__(self, other) -> bool:
        # Note: `type(self)` rather than the module-level name, which the
        # `@depends` decorator rebinds to an `Annotated[...]` alias that
        # cannot be used with `isinstance`.
        if isinstance(other, type(self)):
            return self.revision < other.revision
        if isinstance(other, str):
            return self.revision < other
        return NotImplemented

    def __eq__(self, other) -> bool:
        if isinstance(other, type(self)):
            return self.revision == other.revision
        if isinstance(other, str):
            return self.revision == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.revision)

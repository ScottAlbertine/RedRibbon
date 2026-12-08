from functools import total_ordering


@total_ordering
class Revision:

    def __init__(self, revision: str):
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

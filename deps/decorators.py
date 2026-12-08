from typing import Annotated, _AnnotatedAlias

from fastapi.params import Depends


class _DependsAlias(_AnnotatedAlias, _root=True):
    """An ``Annotated`` alias that also supports ``isinstance``/``issubclass``.

    Plain ``Annotated[...]`` aliases raise ``TypeError`` when used with
    ``isinstance`` or ``issubclass``; these checks delegate to the aliased
    class instead. ``typing.get_origin`` still reports ``Annotated``, so
    FastAPI resolves the metadata as usual.

    Subclassing ``_AnnotatedAlias`` requires the ``_root=True`` keyword
    argument, which opts out of typing's "cannot subclass special typing
    classes" guard (``_AnnotatedAlias`` is itself defined with it).
    """

    def __instancecheck__(self, obj) -> bool:
        return isinstance(obj, self.__origin__)

    def __subclasscheck__(self, cls) -> bool:
        # `issubclass` requires a real class as its first argument, so unwrap
        # another annotated alias (e.g. `issubclass(Thing, Thing)` where both
        # names refer to aliases produced by `depends`).
        if not isinstance(cls, type):
            origin = getattr(cls, "__origin__", None)
            if isinstance(origin, type):
                cls = origin
        return issubclass(cls, self.__origin__)


def depends[T](decorated: type[T]) -> type[T]:
    """Wrap a dependency class so it can be injected via FastAPI's ``Depends``.

    Returns the class annotated with ``Depends(decorated)``, allowing it to be
    used directly as a parameter type hint instead of writing
    ``Annotated[SomeClass, Depends(SomeClass)]`` at every use site. It can be
    applied as a decorator on the dependency class itself::

        @depends
        class RequestedRevision:

            def __init__(self, revision: str = Header()):
                self.revision = revision

        @app.get("/some-path")
        async def get_data(revision: RequestedRevision) -> dict[str, Any]:
            ...

    The returned alias behaves like ``Annotated[...]`` for type hints and
    FastAPI dependency injection, and additionally supports
    ``isinstance``/``issubclass`` checks against the original class::

        assert isinstance(get_data_revision, RequestedRevision)
    """
    return _DependsAlias(decorated, (Depends(decorated),))
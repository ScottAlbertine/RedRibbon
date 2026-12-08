from typing import Annotated

from fastapi.params import Depends


def depends[T](decorated: type[T]) -> Annotated[type[T], Depends]:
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
    """
    return Annotated[decorated, Depends(decorated)]

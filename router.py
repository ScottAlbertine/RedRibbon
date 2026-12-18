"""The heart of RedRibbon: Revision-aware FastAPI routing."""

from collections.abc import Callable
from typing import Any

from fastapi.routing import APIRouter

from revision_map import RevisionMap
from route import RevisionAPIRoute


class RevisionRouter(APIRouter):
    """A :class:`~fastapi.APIRouter` with revision-aware route matching.

    Register each behavioral revision of an endpoint as its own handler, with
    the revision hardcoded in the path::

        router = RevisionRouter()

        @router.get("/2025-06-15/some-path")
        async def get_data(revision: ClientRevision) -> dict[str, Any]:
            ...

        @router.get("/2025-08-15/some-path")
        async def get_data_new(revision: ClientRevision) -> dict[str, Any]:
            ...

        app.include_router(router)

    A request to ``/2025-07-15/some-path`` is routed to the ``2025-06-15``
    handler, the one with the most recent revision *at or before* the requested date,
    because that is how the API behaved on the requested day. If you want the
    requested revision (``2025-07-15``), use the :class:`~deps.ClientRevision`
    dependency.

    **Every path registered on this router must start with a valid revision
    date.** If you want an unrevisioned path, register it on a plain
    :class:`~fastapi.APIRouter` instead — attempting to add a route whose
    first segment is missing or malformed raises a :class:`ValueError` at
    registration time.

    For the same reason this router takes no ``prefix`` of its own; prefix one
    at ``include_router()`` time instead.

    Limiting requests to a specific list of revisions — answering ``400`` for
    any other date — is opt-in. Build a :func:`~deps.LimitedRevision` dependency
    with the list and pass it in ``dependencies``::

        router = RevisionRouter(
            dependencies=[LimitedRevision(["2025-06-15", "2025-08-15"])],
        )

    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # ``APIRouter.__init__`` sets ``self.route_class`` from its argument,
        # shadowing any class-level attribute, so force it here.
        kwargs["route_class"] = RevisionAPIRoute
        super().__init__(*args, **kwargs)
        if self.prefix:
            raise ValueError(
                f"A RevisionRouter cannot be constructed with prefix={self.prefix!r}, "
                f"because every path registered on it must start with a revision date. "
                f"Pass the prefix to include_router() instead, e.g. "
                f"app.include_router(router, prefix={self.prefix!r}).",
            )
        self.revision_map = RevisionMap()

    def add_api_route(
        self, path: str, endpoint: Callable[..., Any], *args: Any, **kwargs: Any,
    ) -> None:
        super().add_api_route(path, endpoint, *args, **kwargs)
        route = self.routes[-1]
        if isinstance(route, RevisionAPIRoute):
            route.revision_map = self.revision_map
        self.revision_map.register(path)

    def include_router(self, router: APIRouter, *args: Any, **kwargs: Any) -> None:
        """Reject nesting: a :class:`RevisionRouter` is always childless."""
        raise ValueError(
            "A RevisionRouter cannot include another router, conceptually.",
        )

"""The heart of RedRibbon: Revision-aware FastAPI routing."""

from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from fastapi.routing import APIRouter

from revision import Revision
from revision_map import RevisionMap
from route import RevisionAPIRoute


class RevisionRouter(APIRouter):
    """A :class:`~fastapi.APIRouter` with revision-aware route matching.

    The router is constructed with the list of revisions this deployment
    recognizes — ISO date strings, ``date`` objects, or
    :class:`~revision.Revision` objects::

        router = RevisionRouter(["2025-06-15", "2025-08-15"])

    Register each behavioral revision of an endpoint as its own handler, with
    the revision hardcoded in the path::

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

    **Every path registered on this router must start with a known revision**
    — one of the revisions passed to the constructor. If you want an
    unrevisioned path, register it on a plain :class:`~fastapi.APIRouter`
    instead — attempting to add a route whose first segment is missing,
    malformed, or not one of the known revisions raises a :class:`ValueError`
    at registration time.

    For the same reason this router takes no ``prefix`` of its own; prefix one
    at ``include_router()`` time instead.
    """

    def __init__(
        self,
        valid_revisions: Iterable[str | date | Revision],
        *args: Any,
        **kwargs: Any,
    ) -> None:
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
        # A malformed revision here fails at boot, not at request time.
        self.valid_revisions = frozenset[Revision](Revision(r) for r in valid_revisions)
        self.revision_map = RevisionMap()

    def add_api_route(
        self, path: str, endpoint: Callable[..., Any], *args: Any, **kwargs: Any,
    ) -> None:
        super().add_api_route(path, endpoint, *args, **kwargs)
        route = self.routes[-1]
        if isinstance(route, RevisionAPIRoute):
            if route.revision not in self.valid_revisions:
                raise ValueError(
                    f"Route path {path!r} starts with "
                    f"{route.revision.revision.isoformat()!r}, which is a "
                    f"valid date but not one of the revisions this router was "
                    f"constructed with.",
                )
            route.revision_map = self.revision_map
            route.valid_revisions = self.valid_revisions
        self.revision_map.register(path)

    def include_router(self, router: APIRouter, *args: Any, **kwargs: Any) -> None:
        """Reject nesting: a :class:`RevisionRouter` is always childless."""
        raise ValueError(
            "A RevisionRouter cannot include another router, conceptually.",
        )

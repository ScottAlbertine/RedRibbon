"""Revision-aware FastAPI routing.

The heart of RedRibbon: a router that reads the revision date from the first
segment of a request's path, and routes the request to the handler registered
for the most recent revision *at or before* the requested date. Handlers are
registered with their revision hardcoded in the path (e.g.
``/2025-06-15/some-path``); a request to ``/2025-07-15/some-path`` is served
by the ``2025-06-15`` handler, because that is how the API behaved on the
requested day.

Routing outcomes for ``GET /<revision-str>/<rest>``:

* ``<revision-str>`` is a valid revision and a handler exists for
  ``<rest>`` at or before that revision
    → route to the handler with the most recent such revision.
* ``<revision-str>`` is a valid revision, but no handler exists at or before
  it (the endpoint didn't exist yet on that day)
    → fall through to a normal ``404``. We never "fall forward" to a newer
    handler, because the API did not behave that way on the requested day.
* ``<revision-str>`` is *not* a valid revision (malformed, or not one of the
  known revisions), but ``<rest>`` matches a registered handler
    → raise :class:`~exceptions.InvalidRevision` (``400``).
* ``<rest>`` doesn't match any registered handler
    → fall through to a normal ``404``.
"""

from collections.abc import Callable
from typing import Any

from fastapi.routing import APIRoute, APIRouter
from starlette._utils import get_route_path
from starlette.routing import Match, compile_path
from starlette.types import Scope

from deps.client_revision import VALID_REVISIONS
from exceptions import InvalidRevision
from revision import Revision


class RevisionAPIRoute(APIRoute):
    """An :class:`~fastapi.APIRoute` whose path starts with a revision date.

    Created automatically for every route added to a :class:`RevisionRouter`;
    you should not need to instantiate it directly.
    """

    #: The :class:`RevisionRouter` that owns this route, used to find sibling
    #: handlers (same path, different revisions) for fall-back resolution.
    #: Set by :meth:`RevisionRouter.add_api_route`.
    revision_router: "RevisionRouter | None" = None

    def __init__(self, path: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(path, *args, **kwargs)
        segments = path.split("/")[1:]
        # The path minus the leading revision segment, e.g. "/some-path" for
        # "/2025-06-15/some-path". Requests are matched against *this* path,
        # so any revision date can reach this route.
        self._rest_path = "/" + "/".join(segments[1:])
        self._rest_regex, self._rest_path_format, self._rest_convertors = (
            compile_path(self._rest_path)
        )
        # The revision this handler is hardcoded for. ``None`` for routes
        # whose first segment is not a valid revision — those fall back to
        # plain, exact-path matching.
        self.revision: Revision | None = None
        if segments:
            try:
                revision = Revision(segments[0])
            except InvalidRevision:
                pass
            else:
                if revision in VALID_REVISIONS:
                    self.revision = revision

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if scope["type"] != "http" or self.revision is None:
            return super().matches(scope)

        segments = get_route_path(scope).split("/")[1:]
        if not segments:
            return Match.NONE, {}
        revision_str = segments[0]
        rest = segments[1:]

        rest_match = self._rest_regex.match("/" + "/".join(rest))
        if rest_match is None:
            return Match.NONE, {}

        # This route's endpoint exists, but the requested revision does not,
        # so the request is malformed rather than missing. ``Revision()``
        # raises ``InvalidRevision`` for strings it cannot parse.
        requested = Revision(revision_str)
        if requested not in VALID_REVISIONS:
            raise InvalidRevision(revision_str)

        if requested < self.revision:
            # A newer handler exists for a later day; we must not fall
            # forward to it. (An earlier handler may still match.)
            return Match.NONE, {}
        if requested > self.revision and not self._is_most_recent_past(requested):
            # A more recent handler exists at or before the requested
            # revision; that one should serve the request instead.
            return Match.NONE, {}

        # The path matches and this route wins. Build the child scope the
        # same way Starlette's ``Route.matches`` would — except matched
        # against the revision-less rest of the path, since the request's
        # revision segment differs from this route's.
        matched_params = rest_match.groupdict()
        for key, value in matched_params.items():
            matched_params[key] = self._rest_convertors[key].convert(value)
        path_params = dict(scope.get("path_params", {}))
        path_params.update(matched_params)
        child_scope: Scope = {
            "endpoint": self.endpoint,
            "path_params": path_params,
            "route": self,
        }
        if self.methods and scope["method"] not in self.methods:
            return Match.PARTIAL, child_scope
        return Match.FULL, child_scope

    def _is_most_recent_past(self, requested: Revision) -> bool:
        """Whether this route holds the most recent revision at or before *requested*.

        Sibling handlers are matched on the rest of the path only — method is
        deliberately not considered, so that a request for a known endpoint
        with the wrong method still gets a ``405`` rather than a ``404``.
        """
        if self.revision_router is None:
            return False
        best = max(
            (
                route.revision
                for route in self.revision_router.routes
                if isinstance(route, RevisionAPIRoute)
                and route.revision is not None
                and route._rest_path == self._rest_path
                and route.revision <= requested
            ),
            default=None,
        )
        return best == self.revision


class RevisionRouter(APIRouter):
    """An :class:`~fastapi.APIRouter` with revision-aware route matching.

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
    handler — the most recent handler at or before the requested date. The
    :class:`~deps.ClientRevision` dependency inside the handler receives the
    *requested* revision (``2025-07-15``), not the handler's own.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # ``APIRouter.__init__`` sets ``self.route_class`` from its argument,
        # shadowing any class-level attribute, so force it here.
        kwargs["route_class"] = RevisionAPIRoute
        super().__init__(*args, **kwargs)

    def add_api_route(
        self, path: str, endpoint: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> None:
        super().add_api_route(path, endpoint, *args, **kwargs)
        route = self.routes[-1]
        if isinstance(route, RevisionAPIRoute):
            route.revision_router = self
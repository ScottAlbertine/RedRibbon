"""Revision-aware routing for a single endpoint revision.

Holds :class:`RevisionAPIRoute`, the :class:`~fastapi.routing.APIRoute`
subclass created for every route added to a
:class:`~router.RevisionRouter`. See the :mod:`router` module docstring for
the overall routing model.

"""

from typing import Any, TYPE_CHECKING

from fastapi.routing import APIRoute
from starlette._utils import get_route_path
from starlette.routing import Match, compile_path
from starlette.types import Scope

from exceptions import InvalidRevision
from revision import Revision, VALID_REVISIONS

if TYPE_CHECKING:
    from router import RevisionRouter


class RevisionAPIRoute(APIRoute):
    """A :class:`~fastapi.routing.APIRoute` whose path starts with a revision date.

    Created automatically for every route added to a :class:`~router.RevisionRouter`;
    you should not need to instantiate it directly.

    The first path segment *must* be a known revision (one of
    :data:`~revision.VALID_REVISIONS`) — registering a route whose first
    segment is missing, malformed, or unknown raises a :class:`ValueError`
    at registration time. If you need an unrevisioned path, register it on a
    plain :class:`~fastapi.APIRouter` instead.
    """

    #: The :class:`~router.RevisionRouter` that owns this route, used to find sibling
    #: handlers (same path, different revisions) for fall-back resolution.
    #: Set by :meth:`~router.RevisionRouter.add_api_route`.
    revision_router: "RevisionRouter | None" = None

    def __init__(self, path: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(path, *args, **kwargs)
        # the path always starts with "/", omit the empty first segment that .split()
        # produces
        segments = path.split("/")[1:]
        revision_str = segments[0] if segments else ""
        try:
            revision = Revision(revision_str)
        except InvalidRevision:
            raise ValueError(
                f"Route path {path!r} must start with a revision date "
                f"(e.g. '/2025-06-15/some-path'), but its first segment is "
                f"{revision_str!r}, which is not a valid revision.",
            )
        if revision not in VALID_REVISIONS:
            raise ValueError(
                f"Route path {path!r} starts with {revision_str!r}, which is a "
                f"valid date but not one of the known revisions "
                f"(see revision.VALID_REVISIONS).",
            )
        # The revision this handler is hardcoded for.
        self.revision: Revision = revision
        # The path minus the leading revision segment, e.g. "/some-path" for
        # "/2025-06-15/some-path". Requests are matched against *this* path,
        # so any revision date can reach this route.
        self._rest_path = "/" + "/".join(segments[1:])
        self._rest_regex, self._rest_path_format, self._rest_convertors = (
            compile_path(self._rest_path)
        )

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        """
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
        if scope["type"] != "http":
            return super().matches(scope)

        segments = get_route_path(scope).split("/")[1:]
        if not segments:
            return Match.NONE, {}
        revision_str = segments[0]
        rest = "/" + "/".join(segments[1:])

        rest_match = self._rest_regex.match(rest)
        if rest_match is None:
            # The rest of the route doesn't match, 404
            return Match.NONE, {}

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
        matching_revisions = (
            route.revision
            for route in self.revision_router.routes
            if isinstance(route, RevisionAPIRoute) and
               route._rest_path == self._rest_path and
               route.revision <= requested
        )
        best = max(matching_revisions, default=None)
        return best == self.revision

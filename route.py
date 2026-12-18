"""Revision-aware routing for a single endpoint revision.

Holds :class:`RevisionAPIRoute`, the :class:`~fastapi.routing.APIRoute`
subclass created for every route added to a
:class:`~router.RevisionRouter`. See the :mod:`router` module docstring for
the overall routing model.
"""

from typing import Any

from fastapi.routing import APIRoute, _get_scope_effective_route_context
from starlette._utils import get_route_path
from starlette.routing import Match, compile_path
from starlette.types import Scope

from constants import REQUESTED_REVISION_PARAM
from exceptions import InvalidRevision, MissingRevision
from revision import Revision
from revision_map import RevisionMap, normalize_rest_path
from utils import split_revision


class RevisionAPIRoute(APIRoute):
    """A :class:`~fastapi.routing.APIRoute` whose path starts with a revision date.

    Created automatically for every route added to a :class:`~router.RevisionRouter`;
    you should not need to instantiate it directly.

    The first path segment *must* be a known revision — one of the revisions
    the owning :class:`~router.RevisionRouter` was constructed with. Registering
    a route whose first segment is missing, malformed, or unknown raises a
    :class:`ValueError` at registration time. If you need an unrevisioned
    path, register it on a plain :class:`~fastapi.APIRouter` instead.
    """

    #: The :class:`~RevisionMap` that tells this route about other revisions of its
    # same remaining path. This is shared between all routes on the same
    # :class:`~router.RevisionRouter`. Set by
    # :meth:`~router.RevisionRouter.add_api_route`.
    revision_map: RevisionMap | None = None

    #: The revisions the owning :class:`~router.RevisionRouter` recognizes,
    # used to reject requests for revisions this deployment doesn't know about.
    # Set by :meth:`~router.RevisionRouter.add_api_route`.
    valid_revisions: frozenset[Revision] | None = None

    def __init__(self, path: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(path, *args, **kwargs)
        try:
            revision_str, self._rest_path = split_revision(path)
            self.revision = Revision(revision_str)
        except InvalidRevision, MissingRevision:
            raise ValueError(
                f"Route path {path!r} must start with a revision date "
                f"(e.g. '/2025-06-15/some-path'), but its first segment is not a "
                f"valid revision.",
            )
        self._rest_regex, self._rest_path_format, self._rest_convertors = (
            compile_path(self._rest_path)
        )
        self._map_key = normalize_rest_path(self._rest_path)

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        """
        Routing outcomes for ``GET /[<prefix>/]<revision-str>/<rest>``:

        * When the router was included with a prefix, the request path must
          start with that prefix; the prefix is stripped before the revision
          segment is examined, and requests without the prefix never reach
          this route.
        * ``<rest>`` doesn't match any registered handler
            → fall through to a normal ``404``.
        * ``<revision-str>`` is *not* a valid revision (malformed, or not one of
          the known revisions)
            → raise :class:`~exceptions.InvalidRevision` (``400``).
        * ``<revision-str>`` is a valid revision, but ours isn't the newest declared
          revision before it.
            → fall through to a normal ``404``.
        * ``<revision-str>`` is a valid revision and we are the matching revision
          handler.
            → route to our handler with the most recent such revision.
        """
        if scope["type"] != "http":
            return super().matches(scope)

        client_path = get_route_path(scope)  # the path the client actually sent us
        prefix = self._include_prefix(scope)  # the prefix our router was included with
        if prefix:
            if client_path != prefix and not client_path.startswith(prefix + "/"):
                # This route only answers requests under its include prefix.
                return Match.NONE, {}
            client_path = client_path[len(prefix):]  # strip prefix

        try:
            revision_str, rest = split_revision(client_path)
        except MissingRevision:
            # if we can't find a revision, none of our paths will ever match
            return Match.NONE, {}

        rest_match = self._rest_regex.match(rest)
        if rest_match is None:
            # The rest of the route doesn't match, 404
            return Match.NONE, {}

        # this indicates a RedRibbon level bug, unfortunately it's only catchable at
        # request time
        if self.valid_revisions is None:
            return Match.NONE, {}

        requested = Revision(revision_str)
        if requested not in self.valid_revisions:
            raise InvalidRevision(revision_str)

        if requested < self.revision:
            # we're too new for this caller, don't even bother trying to match
            return Match.NONE, {}

        # this indicates a RedRibbon level bug, unfortunately it's only catchable at
        # request time
        if self.revision_map is None:
            return Match.NONE, {}

        if self.revision_map.match(requested, self._map_key) != self.revision:
            # We're not the matched revision
            return Match.NONE, {}

        # From here down, we've won the match. Build the child scope the
        # same way Starlette's ``Route.matches`` would — except matched
        # against the revision-less rest of the path, since the request's
        # revision segment differs from this route's.
        matched_params = rest_match.groupdict()
        for key, value in matched_params.items():
            matched_params[key] = self._rest_convertors[key].convert(value)
        path_params = dict(scope.get("path_params", {}))
        path_params.update(matched_params)
        # Expose the *requested* revision (not necessarily this route's own)
        # so :class:`~deps.ClientRevision` can read it regardless of any
        # include prefix.
        path_params[REQUESTED_REVISION_PARAM] = requested
        child_scope: Scope = {
            "endpoint": self.endpoint, "path_params": path_params, "route": self,
        }
        if self.methods and scope["method"] not in self.methods:
            return Match.PARTIAL, child_scope
        return Match.FULL, child_scope

    def _include_prefix(self, scope: Scope) -> str:
        """Get the prefix applied by ``include_router(prefix=...)``, if any."""
        # Despite this using a private method, this is exactly the canonical way that
        # our parent class gets its unprefixed declared route
        context = _get_scope_effective_route_context(scope)
        if context is not None and context.original_route is self:
            path: str = context.path
            if path != self.path and path.endswith(self.path):
                return path[: -len(self.path)]
        return ""

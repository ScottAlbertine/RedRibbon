#: Reserved key under which a winning :class:`RevisionAPIRoute` records the
#: *requested* revision (the date in the request path, which may differ from
#: the route's own revision) in ``scope["path_params"]``. This lets
#: dependencies like :class:`~deps.ClientRevision` read the requested
#: revision without having to know anything about include prefixes.
REQUESTED_REVISION_PARAM = "redribbon_requested_revision"

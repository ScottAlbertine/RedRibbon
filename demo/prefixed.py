"""A second, demo-only :class:`~router.RevisionRouter`, meant to be included with a
prefix:

    app.include_router(prefixed_router, prefix="/prefixed")

Its routes declare the same revisioned paths as :mod:`demo.main`'s router, but
answer from a different place in the URL. Since a :class:`~router.RevisionRouter`
can't carry a construction-time ``prefix`` (that would push the revision out of
the first segment), this is the supported way to get revisioned routes under a
prefix — and these endpoints exist to prove the prefix is stripped before the
revision is examined, and put back before the handler runs.
"""

from typing import Any

from deps import ClientRevision
from router import RevisionRouter

prefixed_router = RevisionRouter()


@prefixed_router.get("/2025-06-15/some-path")
async def get_prefixed_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-06-15",
    }


@prefixed_router.get("/2025-08-15/some-path")
async def get_prefixed_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-08-15",
    }


@prefixed_router.get("/2025-06-15/item/{item_id}")
async def get_prefixed_item_2025_06_15(
    item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-06-15",
    }


#I think we can chuck this one
@prefixed_router.get("/2025-08-15/item/{item_id}")
async def get_prefixed_item_2025_08_15(
    item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "prefixed-2025-08-15",
    }
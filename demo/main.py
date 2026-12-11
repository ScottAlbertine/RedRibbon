from typing import Any

from fastapi import FastAPI
import uvicorn

from demo.enums import EventType, OldEventType
from deps import ClientRevision
from router import RevisionRouter

app = FastAPI()
router = RevisionRouter()
# TODO: there's another way to prefix a router, by passing the prefix to the router
#  itself, instead of the app.include_router() call. Ceck if there could actually be
#  a use-case for this. If there's a use-case, handle it, and add demo cases to this
#  module. If there's not a use-case, disable it, like we did with .include_router()
prefixed_router = RevisionRouter()


@router.get("/2025-06-15/some-path")
async def get_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-06-15"}


@router.get("/2025-08-15/some-path")
async def get_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-08-15"}


@router.get("/2025-08-15/some-other-path")
async def get_other_data(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "other_behavior": "2025-08-15"}


@router.get("/2025-06-15/versioned-query-param")
async def get_data_from_query_params_2025_06_15(event: OldEventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


@router.get("/2025-08-15/versioned-query-param")
async def get_data_from_query_params_2025_08_15(event: EventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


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


# TODO: check that path params, even the funky ones containing paths themselves,
#  still pass through our new routing


app.include_router(router)
app.include_router(prefixed_router, prefix="/prefixed")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

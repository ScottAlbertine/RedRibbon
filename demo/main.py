from typing import Any

from fastapi import FastAPI
import uvicorn

from demo.enums import EventType, OldEventType
from demo.prefixed import prefixed_router
from deps import ClientRevision
from router import RevisionRouter

app = FastAPI()
router = RevisionRouter()


@router.get("/2025-06-15/some-path")
async def get_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-06-15"}


@router.get("/2025-08-15/some-path")
async def get_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-08-15"}


@router.post("/2025-08-15/some-path")
async def create_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "create 2025-08-15"}


@router.get("/2025-08-15/some-other-path")
async def get_other_data(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "other_behavior": "2025-08-15"}


@router.get("/2025-06-15/item/{item_id}")
async def get_item_2025_06_15(item_id: int, revision: ClientRevision) -> dict[str, Any]:
    """A path param that FastAPI converts, on the older revision."""
    return {
        "item_id": item_id,
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


@router.get("/2025-08-15/item/{new_item_id}")
async def get_item_2025_08_15(
    new_item_id: int, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that FastAPI converts, on the newer revision, with a new name"""
    return {
        "item_id": new_item_id,
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


@router.get("/2025-06-15/files/{file_path:path}")
async def get_file_2025_06_15(
    file_path: str, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that itself contains a path"""
    return {
        "file_path": file_path,
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


# I think we can chuck this one
@router.get("/2025-08-15/files/{file_path:path}")
async def get_file_2025_08_15(
    file_path: str, revision: ClientRevision,
) -> dict[str, Any]:
    """A path param that itself contains a path"""
    return {
        "file_path": file_path,
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


# Two revisions of the *same* endpoint, declared newest-first. Every other
# endpoint in this app is declared oldest-first, so this pair exists to prove
# declaration order doesn't matter: the map sorts by revision, not by insertion.
@router.get("/2025-08-15/gadget")
async def get_gadget_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "2025-08-15",
    }


@router.get("/2025-06-15/gadget")
async def get_gadget_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {
        "requested_revision": revision.revision,
        "behavior": "2025-06-15",
    }


@router.get("/2025-06-15/versioned-query-param")
async def get_data_from_query_params_2025_06_15(event: OldEventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


@router.get("/2025-08-15/versioned-query-param")
async def get_data_from_query_params_2025_08_15(event: EventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


app.include_router(router)
app.include_router(prefixed_router, prefix="/prefixed")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

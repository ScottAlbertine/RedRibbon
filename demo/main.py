from typing import Any

from fastapi import FastAPI
import uvicorn

from demo.enums import EventType, OldEventType
from deps import ClientRevision

app = FastAPI()


@app.get("/2025-06-15/some-path")
async def get_data_2025_06_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-06-15"}


@app.get("/2025-08-15/some-path")
async def get_data_2025_08_15(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "behavior": "2025-08-15"}


@app.get("/2025-08-15/some-other-path")
async def get_other_data(revision: ClientRevision) -> dict[str, Any]:
    return {"requested_revision": revision.revision, "other_behavior": "2025-08-15"}


@app.get("/2025-06-15/versioned-query-param")
async def get_data_from_query_params_2025_06_15(event: OldEventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


@app.get("/2025-08-15/versioned-query-param")
async def get_data_from_query_params_2025_08_15(event: EventType) -> dict[str, Any]:
    """This endpoint simulates a breaking query param change."""
    return {"event": event}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

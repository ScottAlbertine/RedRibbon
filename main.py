from typing import Any

from fastapi import FastAPI, HTTPException
import uvicorn

from deps import RequestedRevision

app = FastAPI()


@app.get("/some-path")
async def get_data(revision: RequestedRevision) -> dict[str, Any]:
    if revision < "2025-06-15":
        raise HTTPException(404)

    if revision < "2025-08-15":
        return {"behavior": "2025-06-15"}
    else:
        return {"behavior": "2025-08-15"}


@app.get("/some-other-path")
async def get_other_data(revision: RequestedRevision) -> dict[str, Any]:
    if revision < "2025-08-15":
        raise HTTPException(404)
    return {"other_behavior": "2025-08-15"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

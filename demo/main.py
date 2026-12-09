from typing import Any

from fastapi import FastAPI
import uvicorn

from deps import ClientRevision

app = FastAPI()


@app.get("/some-path")
async def get_data(revision: ClientRevision("2025-06-15")) -> dict[str, Any]:
    if revision < "2025-08-15":
        return {"behavior": "2025-06-15"}
    else:
        return {"behavior": "2025-08-15"}


@app.get("/some-other-path")
async def get_other_data(revision: ClientRevision("2025-08-15")) -> dict[str, Any]:
    return {"other_behavior": "2025-08-15"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

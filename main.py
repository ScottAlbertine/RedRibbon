from fastapi import FastAPI
import uvicorn

app = FastAPI()


@app.get("/some-path", revision="2025-06-15")
async def read_root():
    return {"behavior": "2025-06-15"}


@app.get("/some-path", revision="2025-08-15")
async def read_root():
    return {"behavior": "2025-08-15"}

@app.get("/some-other-path", revision="2025-08-15")
async def read_root():
    return {"other_behavior": "2025-08-15"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

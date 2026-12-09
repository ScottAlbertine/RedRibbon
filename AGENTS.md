# RedRibbon — Agent Notes

## What this project is

A **library of FastAPI-specific tools**, not a FastAPI server. (the `demo` package exists only as a scratch/demo app and test target.)

The problem being solved: **API revision/versioning**. Public API customers depend on the exact shape of JSON and the formatting of query params/headers, so any change can break client code and slows the API owner down. RedRibbon's approach: the first segment of every API path is an **ISO date string** — "interact with the API as it was on this day." Each different behavioral revision of a specific endpoint is declared as a separate request handler function, with a hardcoded revision. We then provide a modified FastAPI router (currently under development) that routes each request to the appropriate handler function, based on the revision in the request's path. This means you don't have to redeclare every new handler function for every new revision, redeclarations are only needed for behavior changes.

# TODO: I changed the code layout a lot, re-scan and re-add the code layout section here

## Python Toolchain

This is a `direnv` project (`.envrc` uses `layout python3`). The Python virtual environment lives at `.direnv/python-3.15/`.

## Tests

This project uses `pytest` with `asyncio_mode = auto` in `pytest.ini`, so async test functions don't need `@pytest.mark.asyncio`.
The tests against the actual FastAPI server are async so that the test and the server share a traceable stack, for debugging purposes.

### Test Structure

- Test files live in `tests/`
# RedRibbon — Agent Notes

## What this project is

A **library of FastAPI-specific tools**, not a FastAPI server. (the `demo` package exists only as a scratch/demo app and test target.)

The problem being solved: **API revision/versioning**. Public API customers depend on the exact shape of JSON and the formatting of query params/headers, so any change can break client code and slows the API owner down. RedRibbon's approach: every API call carries a `revision` request header containing an **ISO date string** — "interact with the API as it was on this day." Endpoint behavior is guarded in code by checks of that revision, so new behavior only activates for specific revision ranges.

### FastAPI-specific wrinkle (the current focus)

FastAPI resolves an endpoint's dependencies **before** the endpoint's code runs. So some dependencies must themselves depend on the revision, configured **per-endpoint**. Building this tooling is the active work.

## Code layout

- `revision.py` — `Revision` data type: wraps an ISO date, total-ordering, comparable against raw date strings via `_as_date` coercion. `revision.revision` is always a `date`.
- `deps/client_revision.py` — `ClientRevision(minimum, maximum)` factory returning an `Annotated[Revision, Depends(...)]` type hint. Parses/enforces the `revision` header, validates it against `VALID_REVISIONS` (a hardcoded list — placeholder, not final), and 404s when outside the min/max range.
- `deps/decorators.py` — `@depends` helper to turn a dependency class into a usable `Annotated[..., Depends]` type hint.
- `exceptions.py` — `InvalidRevision`, an `HTTPException` subclass (400), raised for unparseable revisions.
- `demo/main.py` — demo endpoints exercising `ClientRevision` with revision-range guards. Run it with `python -m demo.main` from the repo root.

## Conventions

- Guard endpoint behavior with comparisons like `if revision < "2025-08-15":` — `Revision` compares directly against ISO strings.
- Dependency factories return `Annotated[...]` type hints so endpoints just annotate the parameter.

## Python Toolchain

This is a `direnv` project (`.envrc` uses `layout python3`). The Python virtual environment lives at `.direnv/python-3.15/`.

## Tests

This project uses `pytest` with `asyncio_mode = auto` in `pytest.ini`, so async test functions don't need `@pytest.mark.asyncio`.
The tests against the actual FastAPI server are async so that the test and the server share a traceable stack, for debugging purposes.

### Test Structure

- Test files live in `tests/`
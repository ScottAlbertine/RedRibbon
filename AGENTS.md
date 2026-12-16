# RedRibbon — Agent Notes

All paths in this file are relative to the **repository root** — the directory containing this `AGENTS.md`.

## What this project is

A **library of FastAPI-specific tools**, not a FastAPI server.

The problem being solved: **API revision/versioning**. Public API customers depend on the exact shape of JSON and the formatting of query params/headers, so any change can break client code and slows the API owner down. RedRibbon's approach: the first segment of every API path is an **ISO date string** — "interact with the API as it was on this day." Each different behavioral revision of a specific endpoint is declared as a separate request handler function, with a hardcoded revision. We then provide a modified FastAPI router (currently under development) that routes each request to the appropriate handler function, based on the revision in the request's path. This means you don't have to redeclare every new handler function for every new revision, redeclarations are only needed for behavior changes.

## Code Layout

- `router.py` — the core: `RevisionRouter` (an `APIRouter` subclass). Routes are registered with the revision hardcoded in the path (e.g. `/2025-06-15/some-path`); incoming requests are matched against the most recent registered revision at or before the requested date. Never fall forward: a request older than every handler for an endpoint is a 404. Every path registered on a `RevisionRouter` must start with a known revision, or route registration raises `ValueError` at boot.
- `route.py` — `RevisionAPIRoute`, the `APIRoute` subclass that does the per-request revision matching.
- `revision.py` — `Revision`, an orderable `date` wrapper for revision strings
- `utils.py` — path helpers shared by the router/route/map; currently `split_revision`
- `exceptions.py` — `InvalidRevision`, an `HTTPException` (400) raised for malformed/unknown revisions; and `MissingRevision`, a plain `Exception` (no status code) raised for paths with no revision segment at all.
- `deps/` — FastAPI dependencies: `ClientRevision` (the revision requested in the path, validated against the known revision list), `RequestPath`/`RequestPathSegments`/`RequestURL`, and the `depends` decorator.
- `tests/` — the pytest suite; see the **Tests** section below for how it's
  organized.

## Python Toolchain

**direnv is not loaded in agent shells and can't be made to be**: agent commands run as a fresh non-interactive, non-login `bash -c` (bash 3.2, `$BASH_ENV`/`$ENV` unset) that reads no startup files, so the `direnv hook zsh` in `~/.zshrc` never fires. Don't try to activate it — use the venv by its exact path:

```bash
./.direnv/python-3.15/bin/python -m pytest -q    # from the repository root
```

- Use `.direnv/python-3.15/` **exactly**. There is no `.direnv/bin/`, and don't glob `.direnv/python-*`: the version suffix isn't stable across shells, since `layout python3` picks `/opt/homebrew/bin/python3` (3.15) interactively but `/usr/bin/python3` (3.9) in an agent shell, and running `direnv` from here would build a second, dependency-free `python-3.9` venv that a glob might pick.
- Install deps with `./.direnv/python-3.15/bin/pip install -r requirements-dev.txt`.
- The IDE's configured project interpreter is this same venv, so anything launched through the IDE already uses it — only agent terminal commands need the explicit path.
- Never mask a wrong interpreter with `2>/dev/null || true` or a `|| python3` fallback — fail loudly.

## Tests

This project uses `pytest` with `asyncio_mode = auto` in `pytest.ini`, so async test functions don't need `@pytest.mark.asyncio`.
The tests against the actual FastAPI server are async so that the test and the server share a traceable stack, for debugging purposes.

### Test structure

- Test files live in `tests/`, one module per feature: `test_basic.py`
  (core revision matching: exact matches, fall back, no fall forward, malformed
  and missing revisions, methods, 404s, OpenAPI), `test_prefixed.py`,
  `test_query_params.py`, `test_path_params.py`, `test_declaration_order.py`.
- Each feature module is **self-contained**: it builds its own FastAPI app with
  its own routers and handlers. Duplication of handlers between modules is
  fine, and intended — there is deliberately no canonical demo app for the
  tests to share.
- Tests exercise the app through `httpx.AsyncClient` over ASGI transport.
  `tests/conftest.py` contains a single `app_client` fixture *factory* — the
  only place an `AsyncClient` is constructed — and each module's `client`
  fixture is a two-line wrapper around it, bound to that module's app.

# RedRibbon — Agent Notes

## Python Toolchain

This is a `direnv` project (`.envrc` uses `layout python3`). The Python virtual environment lives at `.direnv/python-3.15/`.

## Tests

This project uses `pytest` with `asyncio_mode = auto` in `pytest.ini`), so async test functions don't need `@pytest.mark.asyncio`.
The tests against the actual FastAPI server are async so that the test and the server share a traceable stack, for debugging purposes.

### Test Structure

- Test files live in `tests/`

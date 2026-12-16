from collections.abc import Callable

from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
import pytest


@pytest.fixture
def app_client() -> Callable[[FastAPI], AsyncClient]:
    """Fixture *factory*: call it with a FastAPI app to get an ``AsyncClient``
    for that app.

    ``AsyncClient`` is itself an async context manager, so tests use it like:

        async def test_something(app_client: ...) -> None:
            async with app_client(app) as client:
                response = await client.get("/...")

    A feature test module with its own app can collapse this into a
    one-line shadowing fixture:

        @pytest.fixture
        async def client(app_client) -> AsyncIterator[AsyncClient]:
            async with app_client(app) as client:
                yield client
    """

    def make(app: FastAPI) -> AsyncClient:
        return AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test",
        )

    return make

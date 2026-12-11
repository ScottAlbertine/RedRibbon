from collections.abc import AsyncIterator

from httpx2 import ASGITransport, AsyncClient
import pytest

from demo.main import app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test",
    ) as client:
        yield client


async def test_unknown_route_returns_404(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")
    assert response.status_code == 404


async def test_no_fuzzy_revisions(client: AsyncClient) -> None:
    response = await client.get("/2025-06-16/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'2025-06-16' is not a valid revision"}


async def test_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/2025-05-15/some-path")
    assert response.status_code == 404


async def test_exact_match(client: AsyncClient) -> None:
    response = await client.get("/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-07-15",
    }


async def test_new_revision(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-08-15",
        "requested_revision": "2025-08-15",
    }


async def test_new_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-09-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-08-15", "requested_revision": "2025-09-15",
    }


@pytest.mark.parametrize("revision", ["garbage", "", "2025-13-45"])
async def test_malformed_revision_path_returns_400(
    client: AsyncClient, revision: str,
) -> None:
    # Use an absolute URL: a relative "//some-path" would be normalized by
    # httpx into a network-path reference before it ever reaches the server.
    response = await client.get(f"{client.base_url}/{revision}/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'{revision}' is not a valid revision"}


async def test_routing_still_works(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-other-path")
    assert response.status_code == 200
    assert response.json() == {
        "other_behavior": "2025-08-15", "requested_revision": "2025-08-15",
    }


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
async def test_wrong_method_returns_405(client: AsyncClient, method: str) -> None:
    response = await client.request(method, "/2025-06-15/some-path")
    assert response.status_code == 405


async def test_wrong_method_on_fall_back_path_returns_405(client: AsyncClient) -> None:
    """A fall-back path with the wrong method is a 405, not a 404.

    This is because on 2025-07-15, there was no POST handler for /some-path.
    # TODO: make a POST 2025-08-15 handler, see that this still passes.
    """
    response = await client.post("/2025-07-15/some-path")
    assert response.status_code == 405


@pytest.mark.parametrize("path", ["/", "/2025-06-15/", "/garbage/does-not-exist"])
async def test_unmatched_paths_return_404(client: AsyncClient, path: str) -> None:
    """Paths no handler exists for are 404, even with a malformed revision.

    A malformed revision is only a 400 when the rest of the path matches a
    registered endpoint; `/garbage/does-not-exist` matches nothing on any
    revision, so it is simply not found.
    """
    response = await client.get(path)
    assert response.status_code == 404


async def test_fall_back_uses_old_query_param_enum(client: AsyncClient) -> None:
    """A fall-back request is validated against the handler it was routed to."""
    response = await client.get("/2025-07-15/versioned-query-param?event=impression")
    assert response.status_code == 200
    assert response.json() == {"event": "impression"}


async def test_fall_back_rejects_query_param_value_added_later(
    client: AsyncClient,
) -> None:
    """The 2025-06-15 handler doesn't know the new enum value, so it rejects it."""
    response = await client.get("/2025-07-15/versioned-query-param?event=view")
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'impression', 'click' or 'conversion'"},
                "input": "view",
                "loc": ["query", "event"],
                "msg": "Input should be 'impression', 'click' or 'conversion'",
                "type": "enum",
            },
        ],
    }


async def test_new_revision_uses_new_query_param_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler accepts the new enum value."""
    response = await client.get("/2025-09-15/versioned-query-param?event=view")
    assert response.status_code == 200
    assert response.json() == {"event": "view"}


async def test_new_revision_rejects_old_query_param_enum(client: AsyncClient) -> None:
    """The 2025-08-15 handler rejects the old enum value."""
    response = await client.get("/2025-09-15/versioned-query-param?event=impression")
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "ctx": {"expected": "'view', 'tap' or 'buy'"},
                "input": "impression",
                "loc": ["query", "event"],
                "msg": "Input should be 'view', 'tap' or 'buy'",
                "type": "enum",
            },
        ],
    }


async def test_prefixed_exact_match(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_prefixed_new_revision(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-08-15",
        "requested_revision": "2025-08-15",
    }


async def test_prefixed_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-07-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "prefixed-2025-06-15",
        "requested_revision": "2025-07-15",
    }


async def test_prefixed_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-05-15/some-path")
    assert response.status_code == 404


async def test_prefixed_malformed_revision_returns_400(client: AsyncClient) -> None:
    response = await client.get("/prefixed/garbage/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


async def test_prefixed_unknown_path_returns_404(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-06-15/does-not-exist")
    assert response.status_code == 404


async def test_prefixed_wrong_method_returns_405(client: AsyncClient) -> None:
    response = await client.post("/prefixed/2025-06-15/some-path")
    assert response.status_code == 405


async def test_unprefixed_router_does_not_answer_prefixed_paths(
    client: AsyncClient,
) -> None:
    """The unprefixed router's routes must not swallow prefixed requests."""
    response = await client.get("/prefixed/2025-06-15/some-other-path")
    assert response.status_code == 404


async def test_prefixed_router_does_not_answer_unprefixed_paths(
    client: AsyncClient,
) -> None:
    """Identical paths on the two routers resolve independently."""
    response = await client.get("/2025-06-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "2025-06-15",
        "requested_revision": "2025-06-15",
    }


async def test_app_level_routes_still_work(client: AsyncClient) -> None:
    """FastAPI's own routes (/docs etc.) are unaffected by the revision router."""
    response = await client.get("/docs")
    assert response.status_code == 200


def test_openapi_schema_lists_registered_revisions() -> None:
    schema = app.openapi()
    assert sorted(schema["paths"]) == [
        "/2025-06-15/some-path",
        "/2025-06-15/versioned-query-param",
        "/2025-08-15/some-other-path",
        "/2025-08-15/some-path",
        "/2025-08-15/versioned-query-param",
        "/prefixed/2025-06-15/some-path",
        "/prefixed/2025-08-15/some-path",
    ]

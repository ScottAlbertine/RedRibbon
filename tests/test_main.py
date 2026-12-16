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


@pytest.mark.parametrize("revision", ["garbage", "2025-13-45"])
async def test_malformed_revision_path_returns_400(
    client: AsyncClient, revision: str,
) -> None:
    response = await client.get(f"/{revision}/some-path")
    assert response.status_code == 400
    assert response.json() == {"detail": f"'{revision}' is not a valid revision"}


async def test_missing_revision_segment_returns_404(client: AsyncClient) -> None:
    """An empty revision segment is a *missing* revision, not a malformed one.

    ``//some-path`` carries no revision at all, so no revisioned route can ever
    answer it — even though ``/some-path`` is registered and ``garbage`` above
    is a 400. A malformed revision is a bad *value*; this is a missing one.
    """
    # An absolute URL: a relative "//some-path" would be normalized by httpx
    # into a network-path reference before it ever reaches the server.
    response = await client.get(f"{client.base_url}//some-path")
    assert response.status_code == 404


async def test_routing_still_works(client: AsyncClient) -> None:
    response = await client.get("/2025-08-15/some-other-path")
    assert response.status_code == 200
    assert response.json() == {
        "other_behavior": "2025-08-15", "requested_revision": "2025-08-15",
    }


async def test_method_disambiguation(client: AsyncClient) -> None:
    response = await client.post("/2025-08-15/some-path")
    assert response.status_code == 200
    assert response.json() == {
        "behavior": "create 2025-08-15",
        "requested_revision": "2025-08-15",
    }


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
async def test_wrong_method_returns_405(client: AsyncClient, method: str) -> None:
    response = await client.request(method, "/2025-06-15/some-path")
    assert response.status_code == 405


async def test_wrong_method_on_fall_back_path_returns_405(client: AsyncClient) -> None:
    """A fall-back path with the wrong method is a 405, not a 404.

    This is because on 2025-07-15, there was no POST handler for /some-path.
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
        "/2025-06-15/files/{file_path}",
        "/2025-06-15/gadget",
        "/2025-06-15/item/{item_id}",
        "/2025-06-15/some-path",
        "/2025-06-15/versioned-query-param",
        "/2025-08-15/files/{file_path}",
        "/2025-08-15/gadget",
        "/2025-08-15/item/{new_item_id}",
        "/2025-08-15/some-other-path",
        "/2025-08-15/some-path",
        "/2025-08-15/versioned-query-param",
        "/prefixed/2025-06-15/item/{item_id}",
        "/prefixed/2025-06-15/some-path",
        "/prefixed/2025-08-15/item/{item_id}",
        "/prefixed/2025-08-15/some-path",
    ]


# --- Path params -----------------------------------------------------------------
#
# Paths on a RevisionRouter are matched against the *rest* of the request path, so
# ordinary FastAPI path params — including `{...:path}` ones that swallow slashes —
# have to keep working on top of the revision matching.


async def test_path_param_exact_match(client: AsyncClient) -> None:
    """The route's convertors run, so the handler receives an `int`, not a `str`."""
    response = await client.get("/2025-08-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }


async def test_path_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_path_param_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/2025-05-15/item/7")
    assert response.status_code == 404


async def test_path_param_validation_still_applies(client: AsyncClient) -> None:
    """A path param that doesn't fit its convertor is a 422, as usual."""
    response = await client.get("/2025-08-15/item/not-a-number")
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["path", "new_item_id"]


async def test_path_param_malformed_revision_returns_400(client: AsyncClient) -> None:
    response = await client.get("/garbage/item/7")
    assert response.status_code == 400
    assert response.json() == {"detail": "'garbage' is not a valid revision"}


async def test_path_param_wrong_method_returns_405(client: AsyncClient) -> None:
    response = await client.post("/2025-08-15/item/7")
    assert response.status_code == 405


async def test_path_param_route_does_not_swallow_extra_segments(
    client: AsyncClient,
) -> None:
    """`{item_id}` is a single segment; a deeper path is somebody else's problem."""
    response = await client.get("/2025-08-15/item/7/extra")
    assert response.status_code == 404


@pytest.mark.parametrize(
    "path,expected",
    [
        ("/2025-06-15/files/report.pdf", "report.pdf"),
        ("/2025-08-15/files/reports/2025/q3.pdf", "reports/2025/q3.pdf"),
    ],
)
async def test_path_converter_param(
    client: AsyncClient, path: str, expected: str,
) -> None:
    """A `{...:path}` param keeps the slashes it swallows."""
    response = await client.get(path)
    assert response.status_code == 200
    assert response.json()["file_path"] == expected


async def test_path_converter_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/2025-07-15/files/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "reports/q3.pdf",
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_path_converter_param_new_revision(client: AsyncClient) -> None:
    response = await client.get("/2025-09-15/files/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "reports/q3.pdf",
        "requested_revision": "2025-09-15",
        "behavior": "2025-08-15",
    }


async def test_path_param_value_that_looks_like_a_revision(client: AsyncClient) -> None:
    """Only the *first* segment is the revision; the rest is passed through verbatim,
    even when it contains something that looks like a revision of its own."""
    response = await client.get("/2025-08-15/files/2025-06-15/reports/q3.pdf")
    assert response.status_code == 200
    assert response.json() == {
        "file_path": "2025-06-15/reports/q3.pdf",
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }


async def test_prefixed_path_param_exact_match(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-08-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-08-15",
        "behavior": "prefixed-2025-08-15",
    }


async def test_prefixed_path_param_revision_fall_back(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-07-15/item/7")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": 7,
        "requested_revision": "2025-07-15",
        "behavior": "prefixed-2025-06-15",
    }


async def test_prefixed_path_param_no_fall_forward(client: AsyncClient) -> None:
    response = await client.get("/prefixed/2025-05-15/item/7")
    assert response.status_code == 404


async def test_prefixed_path_param_does_not_reach_the_other_router(
    client: AsyncClient,
) -> None:
    """The unprefixed router's `/files/{file_path:path}` doesn't answer prefixed
    requests."""
    response = await client.get("/prefixed/2025-06-15/files/reports/q3.pdf")
    assert response.status_code == 404


# --- Declaration order ----------------------------------------------------------
#
# `/gadget`'s two revisions are registered newest-first, unlike every other
# endpoint in the demo app. Matching has to sort by revision rather than rely on
# insertion order.


async def test_newest_first_declaration_hits_the_newest_revision(
    client: AsyncClient,
) -> None:
    response = await client.get("/2025-08-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-08-15",
        "behavior": "2025-08-15",
    }


async def test_newest_first_declaration_falls_back(client: AsyncClient) -> None:
    """The older revision is still reachable, despite having been declared last."""
    response = await client.get("/2025-07-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-07-15",
        "behavior": "2025-06-15",
    }


async def test_newest_first_declaration_falls_forward(client: AsyncClient) -> None:
    """And a request past the newest declared revision still gets it."""
    response = await client.get("/2025-12-15/gadget")
    assert response.status_code == 200
    assert response.json() == {
        "requested_revision": "2025-12-15",
        "behavior": "2025-08-15",
    }

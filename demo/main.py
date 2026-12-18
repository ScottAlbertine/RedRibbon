"""A small demo API built with RedRibbon, showing how revision-aware
routing works in practice.

The demo is a fictional store API. The point is not the business logic —
it's how the same URL behaves differently depending on the date the client
requests it on, and how RedRibbon does the routing for you.

Run it from the repository root::

    .direnv/python-3.15/bin/python -m demo.main

then try these URLs in order and watch which handler answers:

    GET  /shop/2025-03-15/prices/widget  -> 2024-01-15 handler (fall back)
    GET  /shop/2025-07-15/prices/widget  -> 2025-07-15 handler (exact match)
    POST /shop/2025-09-15/users/1/orders -> 404 (behavior didn't exist yet)
    POST /shop/2025-10-15/users/1/orders -> place an order (new behavior)
    GET  /shop/garbage/prices/widget     -> 400 (malformed revision)
    GET  /shop/2025-03-15/prices/widget?currency=eur -> 400 (query param
         behavior also changes per revision; ``eur`` only works on the
         2025-07-15 revision)
    GET  /health                         -> plain, unrevisioned route
"""

from typing import Any

from fastapi import FastAPI, HTTPException, Header

from deps import ClientRevision, LimitedRevision, depends
from router import RevisionRouter

app = FastAPI(
    title="RedRibbon demo",
    description="See the module docstring in demo/main.py for URLs to try.",
)

# ---------------------------------------------------------------------------
# Fake data. A real API would have a database; the demo keeps it in-memory.
# ---------------------------------------------------------------------------

SKUS: dict[str, dict[str, Any]] = {
    "widget": {"name": "Widget", "base_price": 10.00},
    "gadget": {"name": "Gadget", "base_price": 25.00},
}

USERS: dict[int, str] = {1: "Alice", 2: "Bob"}

ORDERS: dict[int, list[dict[str, Any]]] = {}

TAX_RATE = 0.08
CURRENCIES: dict[str, float] = {"usd": 1.0, "eur": 0.92}


# ---------------------------------------------------------------------------
# A custom dependency, defined with RedRibbon's ``depends`` decorator so it
# can be used directly as a parameter annotation (no ``Annotated[..., Depends]``
# boilerplate at every use site).
# ---------------------------------------------------------------------------


@depends
class ClientTier:
    """Which tier of customer is calling, from an optional header.

    Premium clients get extra fields; this is orthogonal to revisions, but
    it shows how RedRibbon dependencies compose with ordinary FastAPI ones.
    """

    def __init__(self, x_client_tier: str | None = Header(default=None)) -> None:
        if x_client_tier is None or x_client_tier not in {"standard", "premium"}:
            self.tier = "standard"
        else:
            self.tier = x_client_tier


# ---------------------------------------------------------------------------
# The revisions this deployment recognizes. In a real deployment this would
# come from configuration or a database; the demo just hardcodes a list.
# Limiting requests to this list is opt-in: the LimitedRevision dependency
# below answers 400 for any requested date that isn't in it. Without the
# dependency, any well-formed date would be routable.
# ---------------------------------------------------------------------------

VALID_REVISION_STRS = [
    "2024-01-15",
    "2024-04-15",
    "2024-07-15",
    "2024-10-15",
    "2025-01-15",
    "2025-02-15",
    "2025-03-15",
    "2025-04-15",
    "2025-05-15",
    "2025-06-15",
    "2025-07-15",
    "2025-08-15",
    "2025-09-15",
    "2025-10-15",
    "2025-11-15",
    "2025-12-15",
]

router = RevisionRouter(
    dependencies=[LimitedRevision(VALID_REVISION_STRS)],
)

# ---------------------------------------------------------------------------
# Revisioned endpoints.
#
# Each behavioral revision of an endpoint is its own handler, with the
# revision hardcoded in the path. A request to any other date is routed to
# the most recent handler at or before that date; a request older than every
# handler for the endpoint is a 404.
# ---------------------------------------------------------------------------


@router.get("/2024-01-15/prices/{sku}")
async def get_price_original(sku: str, currency: str = "usd") -> dict[str, Any]:
    """Original pricing: tax is NOT included, and only USD exists.

    Try ``/2025-06-15/prices/widget`` — that date has no handler of its own,
    so this handler answers instead (it was the behavior in June 2025 too).

    The ``currency`` query param shows that query-param behavior can change
    per revision too: on this revision, ``?currency=eur`` is rejected, while
    the 2025-07-15 revision below accepts it.
    """
    if currency != "usd":
        raise HTTPException(
            status_code=400,
            detail=f"currency={currency!r} is not supported on this revision; try usd",
        )
    product = SKUS.get(sku)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Unknown sku: {sku}")
    return {
        "sku": sku,
        "name": product["name"],
        "price": product["base_price"],
        "currency": "usd",
        "tax_included": False,
    }


@router.get("/2025-07-15/prices/{sku}")
async def get_price_v2(
    sku: str, revision: ClientRevision, tier: ClientTier, currency: str = "usd",
) -> dict[str, Any]:
    """Revised pricing: tax-inclusive prices in USD or EUR, with a breakdown.

    ``revision`` is the revision the client asked for — the one from the
    URL — which is handy for logging, feature flags, or answering
    "what behavior am I getting" introspection.
    """
    rate = CURRENCIES.get(currency)
    if rate is None:
        raise HTTPException(
            status_code=400,
            detail=f"currency={currency!r} is not supported; "
            f"supported: {', '.join(sorted(CURRENCIES))}",
        )
    product = SKUS.get(sku)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Unknown sku: {sku}")
    base = product["base_price"]
    tax = round(base * TAX_RATE, 2)
    body: dict[str, Any] = {
        "sku": sku,
        "name": product["name"],
        "price": round((base + tax) * rate, 2),
        "currency": currency,
        "tax_included": True,
        "requested_revision": revision.revision.isoformat(),
    }
    if tier.tier == "premium":
        body["price_breakdown"] = {"base": base, "tax": tax, "fx_rate": rate}
    return body


@router.post("/2025-10-15/users/{user_id}/orders")
async def place_order_v2(user_id: int, item: dict[str, Any]) -> dict[str, Any]:
    """Placing an order (a behavior that only exists from 2025-10-15 on).

    Try ``POST /2025-09-15/users/1/orders`` — on that date this endpoint
    did not exist, so it's a 404.
    """
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail=f"Unknown user: {user_id}")
    order = {"id": len(ORDERS.get(user_id, [])) + 1, "user": USERS[user_id], "item": item}
    ORDERS.setdefault(user_id, []).append(order)
    return order


@router.get("/2025-10-15/users/{user_id}/orders")
async def list_orders_v2(user_id: int, client_tier: ClientTier) -> dict[str, Any]:
    """List a user's orders, with a per-user total added in this revision."""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail=f"Unknown user: {user_id}")
    orders = ORDERS.get(user_id, [])
    body: dict[str, Any] = {"user": USERS[user_id], "orders": orders}
    if client_tier.tier == "premium":
        body["total_items"] = len(orders)
    return body


# Include the revisioned router under a prefix. The RevisionRouter itself
# takes no prefix — pass it here.
app.include_router(router, prefix="/shop")


# ---------------------------------------------------------------------------
# Plain, unrevisioned routes. Anything that should NOT be revisioned goes
# on an ordinary FastAPI router (or directly on the app).
# ---------------------------------------------------------------------------


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/revisions")
async def list_revisions() -> dict[str, Any]:
    """The revisions this deployment knows about."""
    return {"revisions": sorted(VALID_REVISION_STRS)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
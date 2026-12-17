"""Tests for breaking *request body* changes between revisions.

A single endpoint below simulates the same URL evolving across three
revisions of its request body:

- 2025-04-15 accepts a bare array of line items.
- 2025-06-15 accepts an object whose fields all work in an "old" way.
- 2025-08-15 accepts an object whose fields all work in a "new" way, with additions,
  deletions, renames, type changes, etc.

A fall-back request is validated against the handler it was routed to, so
which schema is in play depends on which revision's handler answered.
"""

from collections.abc import AsyncIterator, Callable
from enum import Enum

from fastapi import FastAPI
from httpx2 import AsyncClient
from pydantic import BaseModel
import pytest

from router import RevisionRouter


# --- The app under test ---------------------------------------------------------

class OldShippingMethod(Enum):
    STANDARD = "standard"
    EXPRESS = "express"
    OVERNIGHT = "overnight"


class ShippingMethod(Enum):
    VIEW = "view"
    TAP = "tap"
    BUY = "buy"


class OldRegion(Enum):
    US_EAST = "us-east"
    EU_WEST = "eu-west"


class Region(Enum):
    US = "us"
    EU = "eu"
    APAC = "apac"


class OldSize(Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class Size(Enum):
    XS = "xs"
    S = "s"
    M = "m"
    L = "l"


class OrderItem(BaseModel):
    sku: str
    quantity: int


class OldAddress(BaseModel):
    region: OldRegion


class Address(BaseModel):
    region: Region


class OldOrder(BaseModel):
    customer_name: str
    total: int
    promo_code: str  # removal
    shipping_method: OldShippingMethod  # renamed
    quantity: str  # type change
    address: OldAddress  # enum values change, in object
    sizes: list[OldSize]  # enum values change, in list


class Order(BaseModel):
    customer_name: str
    total: int
    # promo_code: str  # removed
    coupon_code: str  # added
    delivery_method: str  # renamed
    shipping_method: ShippingMethod  # enum values change
    quantity: int  # type change
    address: Address  # enum values change, in object
    sizes: list[Size]  # enum values change, in list


app = FastAPI()
router = RevisionRouter()


@router.post("/2025-04-15/versioned-request-body")
async def order_2025_04_15(items: list[OrderItem]) -> list[dict[str, object]]:
    """This endpoint is the oldest revision, where we were just taking in line items."""
    return [item.model_dump() for item in items]


@router.post("/2025-06-15/versioned-request-body")
async def order_2025_06_15(order: OldOrder) -> dict[str, object]:
    """This endpoint is a middle revision, where we take in an object."""
    return order.model_dump(mode="json")


@router.post("/2025-08-15/versioned-request-body")
async def order_2025_08_15(order: Order) -> dict[str, object]:
    """This endpoint is the newest revision, where we take in a newer object."""
    return order.model_dump(mode="json")


app.include_router(router)


@pytest.fixture
async def client(
    app_client: Callable[[FastAPI], AsyncClient],
) -> AsyncIterator[AsyncClient]:
    async with app_client(app) as client:
        yield client


# Valid bodies, one per revision.


ARRAY_BODY = [{"sku": "abc", "quantity": 2}, {"sku": "xyz", "quantity": 1}]

OLD_BODY = {
    "customer_name": "ada",
    "total": 10,
    "promo_code": "SAVE10",
    "shipping_method": "standard",
    "quantity": "3",
    "address": {"region": "us-east"},
    "sizes": ["small"],
}

NEW_BODY = {
    "customer_name": "ada",
    "total": 10,
    "coupon_code": "SAVE10",
    "delivery_method": "ground",
    "shipping_method": "view",
    "quantity": 3,
    "address": {"region": "us"},
    "sizes": ["xs"],
}


# --- Tests: body shape -----------------------------------------------------------


async def test_array_revision_accepts_array(client: AsyncClient) -> None:
    """The 2025-04-15 handler accepts a bare array of line items."""
    response = await client.post("/2025-04-15/versioned-request-body", json=ARRAY_BODY)
    assert response.status_code == 200
    assert response.json() == ARRAY_BODY


async def test_fall_back_to_array_revision(client: AsyncClient) -> None:
    """A fall-back request before 2025-06-15 is routed to the array handler."""
    response = await client.post("/2025-05-15/versioned-request-body", json=ARRAY_BODY)
    assert response.status_code == 200
    assert response.json() == ARRAY_BODY


async def test_fall_back_to_array_revision_rejects_object(client: AsyncClient) -> None:
    """The array handler rejects an object body, at the root of the body."""
    response = await client.post("/2025-05-15/versioned-request-body", json=OLD_BODY)
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "input": OLD_BODY,
                "loc": ["body"],
                "msg": "Input should be a valid list",
                "type": "list_type",
            },
        ],
    }


@pytest.mark.parametrize("revision", ["2025-06-15", "2025-08-15"])
async def test_object_revisions_reject_array(
    revision: str, client: AsyncClient,
) -> None:
    """The object handlers reject an array body, at the root of the body."""
    response = await client.post(
        f"/{revision}/versioned-request-body", json=ARRAY_BODY,
    )
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "input": ARRAY_BODY,
                "loc": ["body"],
                "msg": "Input should be a valid dictionary or object to extract "
                       "fields from",
                "type": "model_attributes_type",
            },
        ],
    }


# --- Tests: the old object revision ----------------------------------------------


async def test_old_revision_accepts_old_object(client: AsyncClient) -> None:
    """The 2025-06-15 handler accepts the old object and echoes it back."""
    response = await client.post("/2025-06-15/versioned-request-body", json=OLD_BODY)
    assert response.status_code == 200
    assert response.json() == OLD_BODY


async def test_fall_back_uses_old_object(client: AsyncClient) -> None:
    """A fall-back request is validated against the handler it was routed to."""
    response = await client.post("/2025-07-15/versioned-request-body", json=OLD_BODY)
    assert response.status_code == 200
    assert response.json() == OLD_BODY


async def test_old_revision_rejects_new_object(client: AsyncClient) -> None:
    """The old handler rejects the new object: missing field, new enum values,
    new types."""
    response = await client.post("/2025-06-15/versioned-request-body", json=NEW_BODY)
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "input": NEW_BODY,
                "loc": ["body", "promo_code"],
                "msg": "Field required",
                "type": "missing",
            },
            {
                "ctx": {"expected": "'standard', 'express' or 'overnight'"},
                "input": "view",
                "loc": ["body", "shipping_method"],
                "msg": "Input should be 'standard', 'express' or 'overnight'",
                "type": "enum",
            },
            {
                "input": 3,
                "loc": ["body", "quantity"],
                "msg": "Input should be a valid string",
                "type": "string_type",
            },
            {
                "ctx": {"expected": "'us-east' or 'eu-west'"},
                "input": "us",
                "loc": ["body", "address", "region"],
                "msg": "Input should be 'us-east' or 'eu-west'",
                "type": "enum",
            },
            {
                "ctx": {"expected": "'small', 'medium' or 'large'"},
                "input": "xs",
                "loc": ["body", "sizes", 0],
                "msg": "Input should be 'small', 'medium' or 'large'",
                "type": "enum",
            },
        ],
    }


# --- Tests: the new object revision ----------------------------------------------


async def test_new_revision_accepts_new_object(client: AsyncClient) -> None:
    """The 2025-08-15 handler accepts the new object and echoes it back."""
    response = await client.post("/2025-08-15/versioned-request-body", json=NEW_BODY)
    assert response.status_code == 200
    assert response.json() == NEW_BODY


async def test_new_revision_rejects_old_object(client: AsyncClient) -> None:
    """The new handler rejects the old object: added fields missing, old enum values,
    old types."""
    response = await client.post("/2025-08-15/versioned-request-body", json=OLD_BODY)
    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "input": OLD_BODY,
                "loc": ["body", "coupon_code"],
                "msg": "Field required",
                "type": "missing",
            },
            {
                "input": OLD_BODY,
                "loc": ["body", "delivery_method"],
                "msg": "Field required",
                "type": "missing",
            },
            {
                "ctx": {"expected": "'view', 'tap' or 'buy'"},
                "input": "standard",
                "loc": ["body", "shipping_method"],
                "msg": "Input should be 'view', 'tap' or 'buy'",
                "type": "enum",
            },
            {
                "ctx": {"expected": "'us', 'eu' or 'apac'"},
                "input": "us-east",
                "loc": ["body", "address", "region"],
                "msg": "Input should be 'us', 'eu' or 'apac'",
                "type": "enum",
            },
            {
                "ctx": {"expected": "'xs', 's', 'm' or 'l'"},
                "input": "small",
                "loc": ["body", "sizes", 0],
                "msg": "Input should be 'xs', 's', 'm' or 'l'",
                "type": "enum",
            },
        ],
    }

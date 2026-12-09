from fastapi.testclient import TestClient
import pytest

from main import app

client = TestClient(app)


def test_unknown_route_returns_404():
    response = client.get("/does-not-exist")
    assert response.status_code == 404


def test_no_fuzzy_revisions():
    response = client.get("/some-path", headers={"revision": "2025-06-16"})
    assert response.status_code == 400
    assert response.json() == {"detail": f"'2025-06-16' is not a valid revision"}


def test_no_fall_forward():
    response = client.get("/some-path", headers={"revision": "2025-05-15"})
    assert response.status_code == 404


def test_exact_match():
    response = client.get("/some-path", headers={"revision": "2025-06-15"})
    assert response.status_code == 200
    assert response.json() == {"behavior": "2025-06-15"}


def test_revision_fall_back():
    response = client.get("/some-path", headers={"revision": "2025-07-15"})
    assert response.status_code == 200
    assert response.json() == {"behavior": "2025-06-15"}


def test_new_revision():
    response = client.get("/some-path", headers={"revision": "2025-08-15"})
    assert response.status_code == 200
    assert response.json() == {"behavior": "2025-08-15"}


def test_new_revision_fall_back():
    response = client.get("/some-path", headers={"revision": "2025-09-15"})
    assert response.status_code == 200
    assert response.json() == {"behavior": "2025-08-15"}


@pytest.mark.parametrize("header", ["garbage", "", "2025-13-45"])
def test_malformed_revision_header_returns_400(header):
    response = client.get("/some-path", headers={"revision": header})
    assert response.status_code == 400
    assert response.json() == {"detail": f"'{header}' is not a valid revision"}


def test_routing_still_works():
    response = client.get("/some-other-path", headers={"revision": "2025-08-15"})
    assert response.status_code == 200
    assert response.json() == {"other_behavior": "2025-08-15"}

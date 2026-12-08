from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_read_root_returns_revision():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"revision": "2025-01-15"}


def test_unknown_route_returns_404():
    response = client.get("/does-not-exist")

    assert response.status_code == 404
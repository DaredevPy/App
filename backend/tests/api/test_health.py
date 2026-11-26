from fastapi.testclient import TestClient

from app.main import create_app


def test_health_root() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "environment": "test"}


def test_health_versioned() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openapi_docs_available() -> None:
    client = TestClient(create_app())
    response = client.get("/docs")
    assert response.status_code == 200

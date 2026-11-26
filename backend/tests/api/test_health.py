from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.endpoints import health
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


def test_readiness_checks_database() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "environment": "test",
    }


def test_readiness_reports_unavailable_database(monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise SQLAlchemyError("banco indisponivel")

    monkeypatch.setattr(health, "text", fail)
    client = TestClient(create_app())

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "error",
        "database": "unavailable",
        "environment": "test",
    }

import uuid

from fastapi.testclient import TestClient

from app.main import create_app


def test_correlation_id_is_generated_when_absent() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert uuid.UUID(response.headers["x-correlation-id"])


def test_correlation_id_is_echoed_when_valid() -> None:
    client = TestClient(create_app())

    response = client.get(
        "/api/v1/health", headers={"X-Correlation-ID": "pedido-123"}
    )

    assert response.status_code == 200
    assert response.headers["x-correlation-id"] == "pedido-123"


def test_correlation_id_is_logged_without_query_details(capsys) -> None:
    client = TestClient(create_app())

    response = client.get(
        "/api/v1/health?token=segredo",
        headers={"X-Correlation-ID": "rastreio-456"},
    )

    output = capsys.readouterr().out
    request_logs = "\n".join(
        line for line in output.splitlines() if "request_completed" in line
    )
    assert response.status_code == 200
    assert "correlation_id=rastreio-456" in request_logs
    assert "segredo" not in request_logs
    assert "token=" not in request_logs

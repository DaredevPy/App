import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.coupon import Coupon
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/coupons"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name="admin")
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        db.add(user)
        db.commit()
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(Coupon).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def csrf_header(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_requires_admin(clean_db) -> None:
    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_create_requires_csrf(clean_db) -> None:
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000},
    )

    assert response.status_code == 403


def test_create_normalizes_and_lists(clean_db) -> None:
    client = authenticated_client()

    created = client.post(
        BASE_URL,
        json={
            "code": " bemvindo10 ",
            "discount_type": "valor_fixo",
            "discount_cents": 1000,
            "usage_limit": 5,
        },
        headers=csrf_header(client),
    )

    assert created.status_code == 201
    assert created.json()["code"] == "BEMVINDO10"
    listed = client.get(BASE_URL).json()["items"]
    assert [item["code"] for item in listed] == ["BEMVINDO10"]
    with SessionLocal() as db:
        audit = db.query(AuditEvent).filter_by(event_type="COUPON_CREATED").count()
        assert audit == 1


def test_duplicate_code_returns_conflict(clean_db) -> None:
    client = authenticated_client()
    headers = csrf_header(client)
    payload = {"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000}

    first = client.post(BASE_URL, json=payload, headers=headers)
    second = client.post(BASE_URL, json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "COUPON_EXISTS"


def test_patch_deactivates_coupon(clean_db) -> None:
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL,
        json={"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000},
        headers=headers,
    ).json()

    patched = client.patch(
        f"{BASE_URL}/{created['id']}", json={"is_active": False}, headers=headers
    )

    assert patched.status_code == 200
    assert patched.json()["is_active"] is False

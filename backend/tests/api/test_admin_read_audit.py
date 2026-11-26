import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"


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


def read_events() -> list[AuditEvent]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(AuditEvent).where(AuditEvent.event_type == "ADMIN_READ")
            )
        )


def test_admin_get_records_read_audit(clean_db) -> None:
    client = authenticated_client()

    response = client.get("/api/v1/admin/categories")

    assert response.status_code == 200
    events = read_events()
    assert len(events) == 1
    assert events[0].actor_email == EMAIL
    assert events[0].details["path"] == "/api/v1/admin/categories"


def test_public_get_does_not_record_read_audit(clean_db) -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/store/categories")

    assert response.status_code == 200
    assert read_events() == []


def test_admin_post_does_not_record_read_audit(clean_db) -> None:
    client = authenticated_client()

    response = client.post(
        "/api/v1/admin/categories",
        json={"name": "Bebidas", "description": None},
        headers={"X-CSRF-Token": client.cookies.get("csrf_token")},
    )

    assert response.status_code == 201
    assert read_events() == []

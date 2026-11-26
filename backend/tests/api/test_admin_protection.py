import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
LOGIN_URL = "/api/v1/admin/auth/login"
PING_URL = "/api/v1/admin/ping"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_user(role_name: str) -> None:
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name=role_name)
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        db.add(user)
        db.commit()


def login(client: TestClient) -> None:
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200


def test_get_without_session_is_denied(clean_db) -> None:
    seed_user("admin")
    client = TestClient(create_app())

    response = client.get(PING_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_get_with_invalid_cookie_is_denied(clean_db) -> None:
    seed_user("admin")
    client = TestClient(create_app(), cookies={"admin_session": "token-invalido"})

    response = client.get(PING_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_get_with_valid_session_is_allowed(clean_db) -> None:
    seed_user("admin")
    client = TestClient(create_app())
    login(client)

    response = client.get(PING_URL)

    assert response.status_code == 200
    assert response.json() == {"pong": True, "role": "admin"}


def test_write_without_csrf_header_is_denied(clean_db) -> None:
    seed_user("admin")
    client = TestClient(create_app())
    login(client)

    denied = client.post(PING_URL)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "CSRF_INVALID"

    allowed = client.post(
        PING_URL, headers={"X-CSRF-Token": client.cookies.get("csrf_token")}
    )
    assert allowed.status_code == 200


def test_role_without_permission_is_denied(clean_db) -> None:
    seed_user("viewer")
    client = TestClient(create_app())
    login(client)

    response = client.get(PING_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"

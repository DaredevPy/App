import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password, hash_token
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
LOGIN_URL = "/api/v1/admin/auth/login"


@pytest.fixture
def admin_user():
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
        yield user.id
        db.query(AuditEvent).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def test_login_success_creates_session_cookie(admin_user) -> None:
    client = TestClient(create_app())
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["email"] == EMAIL
    assert response.json()["user"]["role"] == "admin"
    token = response.cookies.get("admin_session")
    assert token is not None
    set_cookie = response.headers["set-cookie"]
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie

    with SessionLocal() as db:
        session = db.query(UserSession).one()
        assert session.token_hash == hash_token(token)
        assert session.revoked_at is None
        assert db.get(User, admin_user).last_login_at is not None


def test_login_wrong_password_is_rejected(admin_user) -> None:
    client = TestClient(create_app())
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": "errada"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert response.cookies.get("admin_session") is None


def test_unknown_email_uses_same_error(admin_user) -> None:
    client = TestClient(create_app())
    response = client.post(
        LOGIN_URL, json={"email": "desconhecido@example.com", "password": PASSWORD}
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Credenciais invalidas."


def test_inactive_user_cannot_login(admin_user) -> None:
    with SessionLocal() as db:
        user = db.query(User).one()
        user.is_active = False
        db.commit()

    client = TestClient(create_app())
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_repeated_failures_block_login(admin_user) -> None:
    client = TestClient(create_app())
    for _ in range(3):
        response = client.post(
            LOGIN_URL, json={"email": EMAIL, "password": "errada"}
        )
        assert response.status_code == 401

    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


def test_successful_login_clears_failed_attempts(admin_user) -> None:
    client = TestClient(create_app())
    for _ in range(2):
        client.post(LOGIN_URL, json={"email": EMAIL, "password": "errada"})

    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200

    with SessionLocal() as db:
        assert db.query(LoginAttempt).count() == 0


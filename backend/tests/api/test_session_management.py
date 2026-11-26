import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.security import generate_session_token, hash_password, hash_token
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "session@example.com"
PASSWORD = "Senha@123"
LOGIN_URL = "/api/v1/admin/auth/login"
ME_URL = "/api/v1/admin/auth/me"
LOGOUT_URL = "/api/v1/admin/auth/logout"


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


def seed_user() -> uuid.UUID:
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
        return user.id


def add_session(
    user_id: uuid.UUID,
    expires_at: datetime,
    last_seen_at: datetime | None = None,
    revoked_at: datetime | None = None,
) -> str:
    token = generate_session_token()
    with SessionLocal() as db:
        db.add(
            UserSession(
                id=uuid.uuid4(),
                user_id=user_id,
                token_hash=hash_token(token),
                expires_at=expires_at,
                last_seen_at=last_seen_at or datetime.now(timezone.utc),
                revoked_at=revoked_at,
            )
        )
        db.commit()
    return token


def login(client: TestClient) -> None:
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200


def test_me_returns_user_and_session(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())
    login(client)

    response = client.get(ME_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == EMAIL
    assert body["user"]["role"] == "admin"
    assert "expires_at" in body["session"]
    assert body["session"]["idle_timeout_minutes"] > 0


def test_logout_revokes_session_and_clears_cookies(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())
    login(client)
    token = client.cookies.get("admin_session")

    response = client.post(
        LOGOUT_URL, headers={"X-CSRF-Token": client.cookies.get("csrf_token")}
    )

    assert response.status_code == 200
    assert response.json() == {"logged_out": True}
    cookies = response.headers.get_list("set-cookie")
    assert any("admin_session=" in cookie for cookie in cookies)
    assert any("csrf_token=" in cookie for cookie in cookies)

    with SessionLocal() as db:
        assert db.query(UserSession).one().revoked_at is not None

    client.cookies.set("admin_session", token)
    denied = client.get(ME_URL)
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "UNAUTHENTICATED"


def test_logout_without_csrf_header_is_denied(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())
    login(client)

    denied = client.post(LOGOUT_URL)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "CSRF_INVALID"
    assert client.get(ME_URL).status_code == 200


def test_idle_timeout_returns_session_expired(clean_db, monkeypatch) -> None:
    user_id = seed_user()
    now = datetime.now(timezone.utc)
    token = add_session(
        user_id,
        expires_at=now + timedelta(hours=1),
        last_seen_at=now - timedelta(minutes=35),
    )

    class FrozenDatetime:
        @staticmethod
        def now(tz=None):
            return now

    monkeypatch.setattr("app.api.deps.datetime", FrozenDatetime)
    client = TestClient(
        create_app(),
        cookies={"admin_session": token, "csrf_token": "csrf"},
    )

    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "SESSION_EXPIRED"


def test_absolute_expiry_returns_unauthenticated(clean_db) -> None:
    user_id = seed_user()
    now = datetime.now(timezone.utc)
    token = add_session(
        user_id,
        expires_at=now - timedelta(minutes=1),
        last_seen_at=now,
    )
    client = TestClient(
        create_app(),
        cookies={"admin_session": token, "csrf_token": "csrf"},
    )

    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_login_cleans_stale_sessions(clean_db) -> None:
    user_id = seed_user()
    now = datetime.now(timezone.utc)
    add_session(user_id, expires_at=now - timedelta(days=1))
    add_session(
        user_id,
        expires_at=now + timedelta(hours=1),
        revoked_at=now - timedelta(days=1),
    )
    client = TestClient(create_app())

    login(client)

    with SessionLocal() as db:
        assert db.query(UserSession).count() == 1

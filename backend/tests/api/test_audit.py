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

EMAIL = "audit@example.com"
PASSWORD = "Senha@123"
LOGIN_URL = "/api/v1/admin/auth/login"
LOGOUT_URL = "/api/v1/admin/auth/logout"
ME_URL = "/api/v1/admin/auth/me"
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


def seed_user(role_name: str = "admin") -> uuid.UUID:
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name=role_name)
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Auditoria",
            role=role,
        )
        db.add(user)
        db.commit()
        return user.id


def event_types() -> list[str]:
    with SessionLocal() as db:
        rows = db.query(AuditEvent.event_type).order_by(AuditEvent.created_at).all()
        return [row[0] for row in rows]


def event_of_type(event_type: str) -> AuditEvent:
    with SessionLocal() as db:
        return (
            db.query(AuditEvent)
            .filter(AuditEvent.event_type == event_type)
            .order_by(AuditEvent.created_at)
            .first()
        )


def login(client: TestClient) -> None:
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200


def test_successful_login_is_audited(clean_db) -> None:
    user_id = seed_user()
    client = TestClient(create_app())

    login(client)

    event = event_of_type("LOGIN_SUCCESS")
    assert event.event_type == "LOGIN_SUCCESS"
    assert event.actor_id == user_id
    assert event.actor_email == EMAIL
    assert event.details == {"role": "admin"}
    assert event.created_at is not None


def test_failed_login_is_audited_without_password(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())

    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": "errada"})

    assert response.status_code == 401
    assert "errada" not in response.text
    event = event_of_type("LOGIN_FAILED")
    assert event.event_type == "LOGIN_FAILED"
    assert event.actor_email == EMAIL
    assert event.details == {"reason": "invalid_credentials"}
    assert "errada" not in str(event.details)


def test_blocked_login_is_audited(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())
    for _ in range(3):
        client.post(LOGIN_URL, json={"email": EMAIL, "password": "errada"})

    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 429
    types = event_types()
    assert types.count("LOGIN_FAILED") == 3
    assert types.count("LOGIN_BLOCKED") == 1


def test_logout_is_audited(clean_db) -> None:
    user_id = seed_user()
    client = TestClient(create_app())
    login(client)

    response = client.post(
        LOGOUT_URL, headers={"X-CSRF-Token": client.cookies.get("csrf_token")}
    )

    assert response.status_code == 200
    event = event_of_type("LOGOUT")
    assert event.event_type == "LOGOUT"
    assert event.actor_id == user_id
    assert event.details == {"reason": "user_initiated"}


def test_forbidden_access_is_audited(clean_db) -> None:
    seed_user("viewer")
    client = TestClient(create_app())
    login(client)

    response = client.get(PING_URL)

    assert response.status_code == 403
    event = event_of_type("ACCESS_DENIED")
    assert event.event_type == "ACCESS_DENIED"
    assert event.details["path"] == PING_URL
    assert event.details["role"] == "viewer"


def test_csrf_rejection_is_audited(clean_db) -> None:
    seed_user()
    client = TestClient(create_app())
    login(client)

    response = client.post(PING_URL)

    assert response.status_code == 403
    event = event_of_type("CSRF_REJECTED")
    assert event.event_type == "CSRF_REJECTED"
    assert event.details["path"] == PING_URL


def test_session_expiration_is_audited(clean_db, monkeypatch) -> None:
    user_id = seed_user()
    now = datetime.now(timezone.utc)
    token = generate_session_token()
    with SessionLocal() as db:
        db.add(
            UserSession(
                id=uuid.uuid4(),
                user_id=user_id,
                token_hash=hash_token(token),
                expires_at=now + timedelta(hours=1),
                last_seen_at=now - timedelta(minutes=35),
            )
        )
        db.commit()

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
    event = event_of_type("SESSION_EXPIRED")
    assert event.event_type == "SESSION_EXPIRED"
    assert event.actor_id == user_id
    assert event.details == {"reason": "idle_timeout"}

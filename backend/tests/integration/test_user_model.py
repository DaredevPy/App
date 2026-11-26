import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.user import Role, User, UserSession
from app.repositories.users import UserRepository


def make_role(name: str = "admin") -> Role:
    return Role(id=uuid.uuid4(), name=name, description="Administrador")


def make_user(role: Role, email: str = "admin@example.com") -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hash-placeholder",
        full_name="Administrador",
        role=role,
    )


def test_user_belongs_to_role(db_session) -> None:
    role = make_role()
    user = make_user(role)
    db_session.add(user)
    db_session.commit()

    found = UserRepository(db_session).get_by_email("admin@example.com")
    assert found is not None
    assert found.role.name == "admin"
    assert found.is_active is True
    assert found.created_at is not None


def test_email_is_unique(db_session) -> None:
    role = make_role()
    db_session.add_all([make_user(role), make_user(role)])
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_session_token_hash_is_unique(db_session) -> None:
    role = make_role()
    user = make_user(role)
    db_session.add(user)
    db_session.flush()
    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            UserSession(
                id=uuid.uuid4(),
                user_id=user.id,
                token_hash="hash-unico",
                expires_at=now + timedelta(hours=1),
            ),
            UserSession(
                id=uuid.uuid4(),
                user_id=user.id,
                token_hash="hash-unico",
                expires_at=now + timedelta(hours=2),
            ),
        ]
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

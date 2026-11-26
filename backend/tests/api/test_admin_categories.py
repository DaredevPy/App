import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.login_attempt import LoginAttempt
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/categories"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(Category).delete()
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


def authenticated_client(role_name: str = "admin") -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def csrf_header(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_list_without_session_is_denied(clean_db) -> None:
    seed_user("admin")
    client = TestClient(create_app())

    response = client.get(BASE_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_list_with_role_without_permission_is_denied(clean_db) -> None:
    seed_user("viewer")
    client = authenticated_client()

    response = client.get(BASE_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_create_without_csrf_is_denied(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()

    response = client.post(
        BASE_URL, json={"name": "Bebidas", "description": None}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_INVALID"
    with SessionLocal() as db:
        assert db.scalar(select(Category).where(Category.slug == "bebidas")) is None


def test_create_generates_slug_and_audits(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"name": "Congêneres e Bebidas", "description": "  Bebidos  "},
        headers=csrf_header(client),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["slug"] == "congeneres-e-bebidas"
    assert body["description"] == "Bebidos"
    assert body["is_active"] is True
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "CATEGORY_CREATED")
        )
        assert event is not None
        assert event.actor_email == EMAIL
        assert "password" not in str(event.details)


def test_create_with_duplicate_slug_returns_conflict(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()
    headers = csrf_header(client)

    first = client.post(BASE_URL, json={"name": "Frios"}, headers=headers)
    second = client.post(BASE_URL, json={"name": "Frios!"}, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CATEGORY_SLUG_EXISTS"


def test_update_changes_name_and_clears_description(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL, json={"name": "Antigo Nome", "description": " texto "}, headers=headers
    )
    category_id = created.json()["id"]

    updated = client.patch(
        f"{BASE_URL}/{category_id}",
        json={"name": "Novo Nome", "description": None},
        headers=headers,
    )

    assert updated.status_code == 200
    assert updated.json()["name"] == "Novo Nome"
    assert updated.json()["slug"] == "novo-nome"
    assert updated.json()["description"] is None
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "CATEGORY_UPDATED")
        )
        assert event.details["fields"] == ["description", "name"]


def test_update_without_fields_is_rejected(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(BASE_URL, json={"name": "Categoria"}, headers=headers)
    category_id = created.json()["id"]

    response = client.patch(f"{BASE_URL}/{category_id}", json={}, headers=headers)

    assert response.status_code == 422


def test_deactivate_hides_category_from_default_list(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(BASE_URL, json={"name": "Sazonal"}, headers=headers)
    category_id = created.json()["id"]

    deleted = client.delete(f"{BASE_URL}/{category_id}", headers=headers)

    assert deleted.status_code == 200
    assert deleted.json()["is_active"] is False
    visible = client.get(BASE_URL).json()["items"]
    assert visible == []
    all_items = client.get(BASE_URL, params={"include_inactive": True}).json()["items"]
    assert [item["id"] for item in all_items] == [category_id]
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "CATEGORY_DEACTIVATED")
        )
        assert event is not None


def test_get_unknown_category_returns_not_found(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()

    response = client.get(f"{BASE_URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"


def test_list_supports_search_and_pagination(clean_db) -> None:
    seed_user("admin")
    client = authenticated_client()
    headers = csrf_header(client)
    for name in ("Bebidas", "Congelados", "Doces"):
        assert client.post(BASE_URL, json={"name": name}, headers=headers).status_code == 201

    first_page = client.get(BASE_URL, params={"page": 1, "page_size": 1})
    searched = client.get(BASE_URL, params={"search": "beb"})

    assert first_page.status_code == 200
    assert first_page.json()["total"] == 3
    assert first_page.json()["page"] == 1
    assert first_page.json()["page_size"] == 1
    assert len(first_page.json()["items"]) == 1
    assert searched.status_code == 200
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["name"] == "Bebidas"

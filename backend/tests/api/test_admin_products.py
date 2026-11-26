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
from app.models.product import Product
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/products"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_user_and_category() -> uuid.UUID:
    category_id = uuid.uuid4()
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name="admin")
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        category = Category(id=category_id, name="Categoria", slug="categoria")
        db.add_all([user, category])
        db.commit()
    return category_id


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def csrf_header(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_list_without_session_is_denied(clean_db) -> None:
    seed_user_and_category()

    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_create_without_csrf_is_denied(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]

    response = client.post(
        BASE_URL,
        json={"name": "Camiseta", "category_id": category_id, "description": None},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_INVALID"


def test_create_product_with_audit(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]

    response = client.post(
        BASE_URL,
        json={
            "name": "  Camiseta Básica  ",
            "description": " Algodão ",
            "category_id": category_id,
        },
        headers=csrf_header(client),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Camiseta Básica"
    assert body["description"] == "Algodão"
    assert body["status"] == "ativo"
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "PRODUCT_CREATED")
        )
        assert event is not None
        assert event.details["category_id"] == category_id


def test_create_with_unknown_category_is_not_found(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"name": "Produto", "category_id": str(uuid.uuid4())},
        headers=csrf_header(client),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"


def test_update_status_and_description(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    headers = csrf_header(client)
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]
    created = client.post(
        BASE_URL,
        json={"name": "Produto", "category_id": category_id, "description": "antigo"},
        headers=headers,
    )
    product_id = created.json()["id"]

    updated = client.patch(
        f"{BASE_URL}/{product_id}",
        json={"status": "inativo", "description": None},
        headers=headers,
    )

    assert updated.status_code == 200
    assert updated.json()["status"] == "inativo"
    assert updated.json()["description"] is None


def test_invalid_status_is_rejected(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    headers = csrf_header(client)
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]
    created = client.post(
        BASE_URL, json={"name": "Produto", "category_id": category_id}, headers=headers
    )

    response = client.patch(
        f"{BASE_URL}/{created.json()['id']}", json={"status": "fluido"}, headers=headers
    )

    assert response.status_code == 422


def test_archive_hides_product_until_requested(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    headers = csrf_header(client)
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]
    created = client.post(
        BASE_URL, json={"name": "Sazonal", "category_id": category_id}, headers=headers
    )
    product_id = created.json()["id"]

    archived = client.delete(f"{BASE_URL}/{product_id}", headers=headers)

    assert archived.status_code == 200
    assert archived.json()["status"] == "arquivado"
    assert client.get(BASE_URL).json()["items"] == []
    included = client.get(BASE_URL, params={"include_archived": True}).json()["items"]
    assert [item["id"] for item in included] == [product_id]
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "PRODUCT_ARCHIVED")
        )
        assert event is not None


def test_filter_by_category(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]
    headers = csrf_header(client)
    client.post(
        BASE_URL, json={"name": "Produto", "category_id": category_id}, headers=headers
    )

    found = client.get(BASE_URL, params={"category_id": category_id}).json()["items"]
    missing = client.get(BASE_URL, params={"category_id": str(uuid.uuid4())}).json()["items"]

    assert len(found) == 1
    assert missing == []


def test_list_supports_search_and_pagination(clean_db) -> None:
    seed_user_and_category()
    client = authenticated_client()
    headers = csrf_header(client)
    category_id = client.get("/api/v1/admin/categories").json()["items"][0]["id"]
    for name in ("Camiseta Azul", "Camiseta Vermelha", "Calça Jeans"):
        response = client.post(
            BASE_URL,
            json={"name": name, "category_id": category_id},
            headers=headers,
        )
        assert response.status_code == 201

    second_page = client.get(BASE_URL, params={"page": 2, "page_size": 2})
    searched = client.get(BASE_URL, params={"search": "camiseta"})

    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert second_page.json()["page"] == 2
    assert second_page.json()["page_size"] == 2
    assert len(second_page.json()["items"]) == 1
    assert searched.status_code == 200
    assert searched.json()["total"] == 2
    assert {item["name"] for item in searched.json()["items"]} == {
        "Camiseta Azul",
        "Camiseta Vermelha",
    }

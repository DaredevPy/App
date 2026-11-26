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
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
VARIANTS_URL = "/api/v1/admin/products/{product_id}/variants"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_user_and_product() -> uuid.UUID:
    product_id = uuid.uuid4()
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name="admin")
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
        product = Product(id=product_id, category_id=category.id, name="Camiseta")
        db.add_all([user, category, product])
        db.commit()
    return product_id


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
    product_id = seed_user_and_product()

    response = TestClient(create_app()).get(VARIANTS_URL.format(product_id=product_id))

    assert response.status_code == 401


def test_create_without_csrf_is_denied(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()

    response = client.post(
        VARIANTS_URL.format(product_id=product_id),
        json={"sku": "cam-p", "price_cents": 1990},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_INVALID"


def test_create_normalizes_sku_and_audits(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()

    response = client.post(
        VARIANTS_URL.format(product_id=product_id),
        json={
            "sku": "  cam-p  ",
            "color": " preto ",
            "size": "P",
            "price_cents": 1990,
            "weight_grams": 200,
        },
        headers=csrf_header(client),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["sku"] == "CAM-P"
    assert body["color"] == "preto"
    assert body["price_cents"] == 1990
    assert body["is_active"] is True
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "VARIANT_CREATED")
        )
        assert event is not None
        assert event.details["product_id"] == str(product_id)


def test_duplicate_sku_returns_conflict(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()
    headers = csrf_header(client)
    url = VARIANTS_URL.format(product_id=product_id)

    first = client.post(url, json={"sku": "dup", "price_cents": 100}, headers=headers)
    second = client.post(
        url, json={"sku": "DUP", "price_cents": 200}, headers=headers
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "SKU_EXISTS"


def test_negative_price_is_rejected(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()

    response = client.post(
        VARIANTS_URL.format(product_id=product_id),
        json={"sku": "neg", "price_cents": -1},
        headers=csrf_header(client),
    )

    assert response.status_code == 422


def test_update_and_deactivate(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        VARIANTS_URL.format(product_id=product_id),
        json={"sku": "upd", "price_cents": 1000},
        headers=headers,
    )
    variant_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        json={"price_cents": 1250, "size": "M"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["price_cents"] == 1250

    inactive = client.delete(f"/api/v1/admin/variants/{variant_id}", headers=headers)
    assert inactive.status_code == 200
    assert inactive.json()["is_active"] is False
    items = client.get(VARIANTS_URL.format(product_id=product_id)).json()["items"]
    assert items == []
    all_items = client.get(
        VARIANTS_URL.format(product_id=product_id),
        params={"include_inactive": True},
    ).json()["items"]
    assert len(all_items) == 1


def test_list_supports_search_and_pagination(clean_db) -> None:
    product_id = seed_user_and_product()
    client = authenticated_client()
    headers = csrf_header(client)
    url = VARIANTS_URL.format(product_id=product_id)
    for sku in ("CAM-AZUL", "CAM-VERMELHA", "CALCA-JEANS"):
        response = client.post(
            url, json={"sku": sku, "price_cents": 1000}, headers=headers
        )
        assert response.status_code == 201

    second_page = client.get(url, params={"page": 2, "page_size": 2})
    searched = client.get(url, params={"search": "cam"})

    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert second_page.json()["page"] == 2
    assert second_page.json()["page_size"] == 2
    assert len(second_page.json()["items"]) == 1
    assert searched.status_code == 200
    assert searched.json()["total"] == 2
    assert {item["sku"] for item in searched.json()["items"]} == {
        "CAM-AZUL",
        "CAM-VERMELHA",
    }

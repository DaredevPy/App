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
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.login_attempt import LoginAttempt
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/inventory"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(InventoryMovement).delete()
        db.query(Inventory).delete()
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_user_and_variant() -> uuid.UUID:
    variant_id = uuid.uuid4()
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
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id, product_id=product.id, sku="ESTOQUE-API", price_cents=900
        )
        db.add_all([user, category, product, variant])
        db.commit()
    return variant_id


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
    seed_user_and_variant()

    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_create_without_csrf_is_denied(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()

    response = client.post(
        BASE_URL, json={"variant_id": str(variant_id), "quantity": 3}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_INVALID"


def test_initialize_and_list_movements(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()

    created = client.post(
        BASE_URL,
        json={"variant_id": str(variant_id), "quantity": 4, "low_stock_threshold": 1},
        headers=csrf_header(client),
    )

    assert created.status_code == 201
    body = created.json()
    assert body["quantity"] == 4
    assert body["low_stock_threshold"] == 1
    listed = client.get(BASE_URL).json()["items"]
    assert len(listed) == 1
    movements = client.get(f"{BASE_URL}/{body['id']}/movements").json()["items"]
    assert len(movements) == 1
    assert movements[0]["movement_type"] == "entrada_inicial"
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "INVENTORY_INITIALIZED")
        )
        assert event is not None


def test_duplicate_inventory_returns_conflict(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()
    headers = csrf_header(client)
    payload = {"variant_id": str(variant_id), "quantity": 2}

    first = client.post(BASE_URL, json=payload, headers=headers)
    second = client.post(BASE_URL, json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "INVENTORY_EXISTS"


def test_unknown_variant_returns_not_found(clean_db) -> None:
    seed_user_and_variant()
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"variant_id": str(uuid.uuid4()), "quantity": 1},
        headers=csrf_header(client),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "VARIANT_NOT_FOUND"


def test_negative_quantity_is_rejected(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"variant_id": str(variant_id), "quantity": -1},
        headers=csrf_header(client),
    )

    assert response.status_code == 422


def test_record_movement_requires_csrf(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL,
        json={"variant_id": str(variant_id), "quantity": 2},
        headers=headers,
    ).json()

    response = client.post(
        f"{BASE_URL}/{created['id']}/movements",
        json={"movement_type": "entrada", "quantity": 1},
    )

    assert response.status_code == 403


def test_record_movement_updates_stock_and_audit(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL,
        json={"variant_id": str(variant_id), "quantity": 2},
        headers=headers,
    ).json()

    updated = client.post(
        f"{BASE_URL}/{created['id']}/movements",
        json={
            "movement_type": "saida",
            "quantity": 1,
            "notes": "venda manual",
        },
        headers=headers,
    )

    assert updated.status_code == 200
    assert updated.json()["quantity"] == 1
    history = client.get(f"{BASE_URL}/{created['id']}/movements").json()["items"]
    assert [item["movement_type"] for item in history] == ["entrada_inicial", "saida"]
    with SessionLocal() as db:
        event = db.scalar(
            select(AuditEvent).where(
                AuditEvent.event_type == "INVENTORY_MOVEMENT_RECORDED"
            )
        )
        assert event is not None


def test_record_movement_rejects_insufficient_stock(clean_db) -> None:
    variant_id = seed_user_and_variant()
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL,
        json={"variant_id": str(variant_id), "quantity": 1},
        headers=headers,
    ).json()

    response = client.post(
        f"{BASE_URL}/{created['id']}/movements",
        json={"movement_type": "saida", "quantity": 2},
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INSUFFICIENT_STOCK"


def seed_low_stock_scenario() -> None:
    category_id = uuid.uuid4()
    low_product_id = uuid.uuid4()
    normal_product_id = uuid.uuid4()
    inactive_product_id = uuid.uuid4()
    low_variant_id = uuid.uuid4()
    normal_variant_id = uuid.uuid4()
    inactive_variant_id = uuid.uuid4()
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name="admin")
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        db.add_all(
            [
                user,
                Category(id=category_id, name="Categoria", slug="categoria"),
                Product(id=low_product_id, category_id=category_id, name="Baixo"),
                Product(id=normal_product_id, category_id=category_id, name="Normal"),
                Product(id=inactive_product_id, category_id=category_id, name="Inativo"),
                ProductVariant(
                    id=low_variant_id,
                    product_id=low_product_id,
                    sku="BAIXO",
                    price_cents=1000,
                ),
                ProductVariant(
                    id=normal_variant_id,
                    product_id=normal_product_id,
                    sku="NORMAL",
                    price_cents=1000,
                ),
                ProductVariant(
                    id=inactive_variant_id,
                    product_id=inactive_product_id,
                    sku="DESATIVADO",
                    price_cents=1000,
                    is_active=False,
                ),
            ]
        )
        db.commit()
        db.add_all(
            [
                Inventory(
                    id=uuid.uuid4(),
                    variant_id=low_variant_id,
                    quantity=2,
                    low_stock_threshold=5,
                ),
                Inventory(
                    id=uuid.uuid4(),
                    variant_id=normal_variant_id,
                    quantity=10,
                    low_stock_threshold=2,
                ),
                Inventory(
                    id=uuid.uuid4(),
                    variant_id=inactive_variant_id,
                    quantity=0,
                    low_stock_threshold=5,
                ),
            ]
        )
        db.commit()


def test_low_stock_alert_requires_admin(clean_db) -> None:
    seed_low_stock_scenario()

    response = TestClient(create_app()).get(f"{BASE_URL}/alerts/low-stock")

    assert response.status_code == 401


def test_low_stock_alert_returns_only_available_variants(clean_db) -> None:
    seed_low_stock_scenario()
    client = authenticated_client()

    response = client.get(f"{BASE_URL}/alerts/low-stock")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["sku"] == "BAIXO"
    assert body["items"][0]["product_name"] == "Baixo"
    assert body["items"][0]["quantity"] == 2

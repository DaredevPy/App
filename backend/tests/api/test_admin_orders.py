import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.coupon import Coupon
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.login_attempt import LoginAttempt
from app.models.order import Order
from app.models.stock_reservation import StockReservation
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/orders"
STORE_TIMEZONE = ZoneInfo("America/Sao_Paulo")


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(OrderStatusHistory).delete()
        db.query(StockReservation).delete()
        db.query(OrderItem).delete()
        db.query(Order).delete()
        db.query(InventoryMovement).delete()
        db.query(Inventory).delete()
        db.query(Coupon).delete()
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed(clean_db) -> str:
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
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Camiseta")
        variant = ProductVariant(
            id=variant_id,
            product_id=product.id,
            sku="ADMIN-PEDIDO",
            price_cents=1000,
            size="P",
        )
        db.add_all(
            [
                user,
                category,
                product,
                variant,
                Coupon(
                    id=uuid.uuid4(),
                    code="DEZ",
                    discount_type="percentual",
                    percent_basis_points=1000,
                    is_active=True,
                ),
            ]
        )
        db.commit()
        db.add(
            Inventory(
                id=uuid.uuid4(),
                variant_id=variant_id,
                quantity=5,
                low_stock_threshold=1,
            )
        )
        db.commit()
    return str(variant_id)


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def create_order(variant_id: str, email: str = "cliente@example.com") -> str:
    response = TestClient(create_app()).post(
        "/api/v1/store/checkout",
        json={
            "customer_name": "Cliente Teste",
            "customer_email": email,
            "items": [{"variant_id": variant_id, "quantity": 2}],
            "coupon_code": "DEZ",
        },
    )
    assert response.status_code == 201
    return response.json()["order"]["id"]


def test_list_requires_admin_session(clean_db) -> None:
    seed(clean_db)

    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_admin_lists_and_reads_order_snapshot(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)
    client = authenticated_client()

    listed = client.get(BASE_URL)
    detail = client.get(f"{BASE_URL}/{order_id}")

    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == order_id
    assert body["items"][0]["customer_email"] == "cliente@example.com"
    assert body["items"][0]["status"] == "aguardando_pagamento"
    assert detail.status_code == 200
    body = detail.json()
    item = body["items"][0]
    assert item["variant_sku"] == "ADMIN-PEDIDO"
    assert item["product_name"] == "Camiseta"
    assert item["line_total_cents"] == 2000
    assert body["status"] == "aguardando_pagamento"
    assert body["subtotal_cents"] == 2000
    assert body["discount_cents"] == 200
    assert body["total_cents"] == 1800
    assert "access_token_hash" not in body


def test_admin_get_unknown_order_returns_404(clean_db) -> None:
    seed(clean_db)
    client = authenticated_client()

    response = client.get(f"{BASE_URL}/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ORDER_NOT_FOUND"


def test_admin_orders_support_pagination_and_email_filter(clean_db) -> None:
    variant_id = seed(clean_db)
    create_order(variant_id, "primeiro@example.com")
    create_order(variant_id, "segundo@example.com")
    client = authenticated_client()

    first_page = client.get(BASE_URL, params={"page": 1, "page_size": 1})
    filtered = client.get(
        BASE_URL, params={"customer_email": "SEGUNDO@EXAMPLE.COM"}
    )
    invalid = client.get(
        BASE_URL,
        params={"start_date": "2026-11-26", "end_date": "2026-11-25"},
    )

    assert first_page.status_code == 200
    assert first_page.json()["total"] == 2
    assert first_page.json()["page"] == 1
    assert first_page.json()["page_size"] == 1
    assert len(first_page.json()["items"]) == 1
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["customer_email"] == "segundo@example.com"
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "INVALID_DATE_RANGE"


def test_admin_order_date_filter_uses_store_local_day(clean_db) -> None:
    variant_id = seed(clean_db)
    # 22h em America/Sao_Paulo = 01h do dia seguinte em UTC.
    created_at = datetime(
        2026, 11, 26, 22, 0, tzinfo=STORE_TIMEZONE
    ).astimezone(timezone.utc)
    with SessionLocal() as db:
        db.add(
            Order(
                id=uuid.uuid4(),
                customer_name="Cliente Local",
                customer_email="local@example.com",
                subtotal_cents=100,
                discount_cents=0,
                total_cents=100,
                coupon_code=None,
                access_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
                created_at=created_at,
                updated_at=created_at,
            )
        )
        db.commit()
        order_id = str(db.query(Order).one().id)

    client = authenticated_client()
    same_local_day = client.get(
        BASE_URL, params={"start_date": "2026-11-26", "end_date": "2026-11-26"}
    )
    next_local_day = client.get(
        BASE_URL, params={"start_date": "2026-11-27", "end_date": "2026-11-27"}
    )

    assert same_local_day.status_code == 200
    assert same_local_day.json()["total"] == 1
    assert same_local_day.json()["items"][0]["id"] == order_id
    assert created_at.astimezone(STORE_TIMEZONE).date().isoformat() == "2026-11-26"
    assert created_at.date().isoformat() == "2026-11-27"
    assert next_local_day.status_code == 200
    assert next_local_day.json()["total"] == 0

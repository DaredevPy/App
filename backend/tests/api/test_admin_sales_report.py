import csv
import io
import uuid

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
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/reports/sales"


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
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
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id,
            product_id=product.id,
            sku="RELATORIO-VENDAS",
            price_cents=1000,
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
                quantity=10,
                low_stock_threshold=1,
            )
        )
        db.commit()
    return str(variant_id)


def create_orders(variant_id: str) -> None:
    client = TestClient(create_app())
    base_payload = {
        "customer_name": "Cliente Teste",
        "customer_email": "cliente@example.com",
        "items": [{"variant_id": variant_id, "quantity": 2}],
        "coupon_code": "DEZ",
    }
    assert client.post("/api/v1/store/checkout", json=base_payload).status_code == 201
    second_payload = {
        "customer_name": "Cliente Teste",
        "customer_email": "cliente@example.com",
        "items": [{"variant_id": variant_id, "quantity": 1}],
    }
    assert client.post("/api/v1/store/checkout", json=second_payload).status_code == 201


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def test_sales_report_requires_admin(clean_db) -> None:
    seed(clean_db)

    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_sales_report_sums_orders_discounts_and_items(clean_db) -> None:
    variant_id = seed(clean_db)
    create_orders(variant_id)
    client = authenticated_client()

    response = client.get(BASE_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["total_orders"] == 2
    assert body["total_revenue_cents"] == 2800
    assert body["total_discount_cents"] == 200
    assert body["items_sold"] == 3
    assert body["average_order_cents"] == 1400
    assert len(body["by_day"]) == 1
    assert body["by_day"][0]["orders_count"] == 2
    assert body["by_day"][0]["revenue_cents"] == 2800


def test_sales_csv_requires_admin(clean_db) -> None:
    seed(clean_db)

    response = TestClient(create_app()).get(f"{BASE_URL}.csv")

    assert response.status_code == 401


def test_sales_csv_exports_daily_rows(clean_db) -> None:
    variant_id = seed(clean_db)
    create_orders(variant_id)
    client = authenticated_client()

    response = client.get(f"{BASE_URL}.csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="vendas.csv"' in response.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["data", "pedidos", "faturamento_centavos"]
    assert [row[1:] for row in rows[1:]] == [["2", "2800"]]


def test_sales_csv_rejects_invalid_date_range(clean_db) -> None:
    seed(clean_db)
    client = authenticated_client()

    response = client.get(
        f"{BASE_URL}.csv",
        params={"start_date": "2026-11-26", "end_date": "2026-11-25"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_DATE_RANGE"

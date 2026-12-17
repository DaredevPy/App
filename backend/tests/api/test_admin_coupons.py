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
BASE_URL = "/api/v1/admin/coupons"


@pytest.fixture
def clean_db():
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


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def csrf_header(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def seed_catalog_and_orders() -> None:
    variant_id = uuid.uuid4()
    with SessionLocal() as db:
        category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id,
            product_id=product.id,
            sku="CUPOM-RELATORIO",
            price_cents=1000,
        )
        db.add_all(
            [
                category,
                product,
                variant,
                Coupon(
                    id=uuid.uuid4(),
                    code="DEZ",
                    discount_type="percentual",
                    percent_basis_points=1000,
                    used_count=0,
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

    client = TestClient(create_app())
    for coupon in ("DEZ", "DEZ", None):
        payload = {
            "customer_name": "Cliente Teste",
            "customer_email": "cliente@example.com",
            "items": [{"variant_id": str(variant_id), "quantity": 1}],
        }
        if coupon is not None:
            payload["coupon_code"] = coupon
        response = client.post("/api/v1/store/checkout", json=payload)
        assert response.status_code == 201


def test_requires_admin(clean_db) -> None:
    response = TestClient(create_app()).get(BASE_URL)

    assert response.status_code == 401


def test_create_requires_csrf(clean_db) -> None:
    client = authenticated_client()

    response = client.post(
        BASE_URL,
        json={"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000},
    )

    assert response.status_code == 403


def test_create_normalizes_and_lists(clean_db) -> None:
    client = authenticated_client()

    created = client.post(
        BASE_URL,
        json={
            "code": " bemvindo10 ",
            "discount_type": "valor_fixo",
            "discount_cents": 1000,
            "usage_limit": 5,
        },
        headers=csrf_header(client),
    )

    assert created.status_code == 201
    assert created.json()["code"] == "BEMVINDO10"
    listed = client.get(BASE_URL).json()["items"]
    assert [item["code"] for item in listed] == ["BEMVINDO10"]
    with SessionLocal() as db:
        audit = db.query(AuditEvent).filter_by(event_type="COUPON_CREATED").count()
        assert audit == 1


def test_duplicate_code_returns_conflict(clean_db) -> None:
    client = authenticated_client()
    headers = csrf_header(client)
    payload = {"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000}

    first = client.post(BASE_URL, json=payload, headers=headers)
    second = client.post(BASE_URL, json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "COUPON_EXISTS"


def test_patch_deactivates_coupon(clean_db) -> None:
    client = authenticated_client()
    headers = csrf_header(client)
    created = client.post(
        BASE_URL,
        json={"code": "DEZ", "discount_type": "percentual", "percent_basis_points": 1000},
        headers=headers,
    ).json()

    patched = client.patch(
        f"{BASE_URL}/{created['id']}", json={"is_active": False}, headers=headers
    )

    assert patched.status_code == 200
    assert patched.json()["is_active"] is False


def test_usage_report_requires_admin(clean_db) -> None:
    response = TestClient(create_app()).get(f"{BASE_URL}/usage")

    assert response.status_code == 401


def test_usage_report_groups_orders_and_discounts(clean_db) -> None:
    seed_catalog_and_orders()
    client = authenticated_client()

    response = client.get(f"{BASE_URL}/usage")

    assert response.status_code == 200
    body = response.json()
    assert body["total_orders"] == 2
    assert body["total_discount_cents"] == 200
    assert body["items"] == [
        {
            "code": "DEZ",
            "used_count": 2,
            "orders_count": 2,
            "total_discount_cents": 200,
        }
    ]


def test_list_supports_search_and_pagination(clean_db) -> None:
    client = authenticated_client()
    headers = csrf_header(client)
    for code in ("BEMVINDO10", "NAVIDADE20", "SOLDA15"):
        created = client.post(
            BASE_URL,
            json={
                "code": code,
                "discount_type": "percentual",
                "percent_basis_points": 1000,
            },
            headers=headers,
        )
        assert created.status_code == 201

    second_page = client.get(BASE_URL, params={"page": 2, "page_size": 2})
    searched = client.get(BASE_URL, params={"search": "10"})

    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert second_page.json()["page"] == 2
    assert second_page.json()["page_size"] == 2
    assert len(second_page.json()["items"]) == 1
    assert searched.status_code == 200
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["code"] == "BEMVINDO10"


def test_usage_csv_requires_admin(clean_db) -> None:
    response = TestClient(create_app()).get(f"{BASE_URL}/usage.csv")

    assert response.status_code == 401


def test_usage_csv_exports_rows(clean_db) -> None:
    seed_catalog_and_orders()
    client = authenticated_client()

    response = client.get(f"{BASE_URL}/usage.csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="cupons.csv"' in response.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["codigo", "usos", "pedidos", "desconto_centavos"]
    assert rows[1] == ["DEZ", "2", "2", "200"]


def test_usage_csv_rejects_invalid_date_range(clean_db) -> None:
    client = authenticated_client()

    response = client.get(
        f"{BASE_URL}/usage.csv",
        params={"start_date": "2026-11-26", "end_date": "2026-11-25"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_DATE_RANGE"

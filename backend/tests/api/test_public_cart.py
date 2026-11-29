import sys
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.coupon import Coupon
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

BASE_URL = "/api/v1/store/cart"


def _release_fixture_resources(original_error: Exception | None) -> None:
    """Tenta limpar registros e tabelas sem mascarar a excecao original."""
    cleanup_error: Exception | None = None
    try:
        with SessionLocal() as db:
            try:
                db.query(AuditEvent).delete()
                db.query(InventoryMovement).delete()
                db.query(Inventory).delete()
                db.query(Coupon).delete()
                db.query(ProductVariant).delete()
                db.query(Product).delete()
                db.query(Category).delete()
                db.query(UserSession).delete()
                db.query(User).delete()
                db.query(Role).delete()
                db.commit()
            except Exception as exc:
                db.rollback()
                cleanup_error = exc
    except Exception as exc:
        cleanup_error = exc
    try:
        Base.metadata.drop_all(engine)
    except Exception as exc:
        if cleanup_error is None:
            cleanup_error = exc
    if cleanup_error is not None and original_error is None:
        raise cleanup_error


@pytest.fixture
def cart_data():
    try:
        Base.metadata.create_all(engine)
        active_variant_id = uuid.uuid4()
        inactive_variant_id = uuid.uuid4()
        archived_variant_id = uuid.uuid4()
        with SessionLocal() as db:
            category = Category(id=uuid.uuid4(), name="Roupas", slug="roupas")
            product = Product(
                id=uuid.uuid4(), category_id=category.id, name="Camiseta"
            )
            archived = Product(
                id=uuid.uuid4(),
                category_id=category.id,
                name="Arquivada",
                status="arquivado",
            )
            db.add_all(
                [
                    category,
                    product,
                    archived,
                    ProductVariant(
                        id=active_variant_id,
                        product_id=product.id,
                        sku="ATIVA",
                        price_cents=1990,
                    ),
                    ProductVariant(
                        id=inactive_variant_id,
                        product_id=product.id,
                        sku="INATIVA",
                        price_cents=1000,
                        is_active=False,
                    ),
                    ProductVariant(
                        id=archived_variant_id,
                        product_id=archived.id,
                        sku="ARQUIVADA",
                        price_cents=500,
                    ),
                ]
            )
            db.commit()
            db.add_all(
                [
                    Inventory(
                        id=uuid.uuid4(),
                        variant_id=active_variant_id,
                        quantity=3,
                        low_stock_threshold=1,
                    ),
                    Inventory(
                        id=uuid.uuid4(),
                        variant_id=inactive_variant_id,
                        quantity=9,
                        low_stock_threshold=0,
                    ),
                ]
            )
            db.commit()
        yield {
            "active": str(active_variant_id),
            "inactive": str(inactive_variant_id),
            "archived": str(archived_variant_id),
        }
    finally:
        active_error = sys.exc_info()[1]
        _release_fixture_resources(
            active_error if isinstance(active_error, Exception) else None
        )


def test_validation_recalculates_price_and_aggregates_duplicates(cart_data) -> None:
    client = TestClient(create_app())

    response = client.post(
        f"{BASE_URL}/validate",
        json={
            "items": [
                {
                    "variant_id": cart_data["active"],
                    "quantity": 1,
                    "unit_price_cents": 1,
                },
                {"variant_id": cart_data["active"], "quantity": 2},
            ]
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["unit_price_cents"] == 1990
    assert body["items"][0]["quantity"] == 3
    assert body["items"][0]["line_total_cents"] == 5970
    assert body["subtotal_cents"] == 5970


def test_insufficient_stock_returns_error(cart_data) -> None:
    client = TestClient(create_app())

    response = client.post(
        f"{BASE_URL}/validate",
        json={"items": [{"variant_id": cart_data["active"], "quantity": 4}]},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CART_UNAVAILABLE"
    assert response.json()["error"]["details"]["items"][0]["code"] == "INSUFFICIENT_STOCK"


def test_unavailable_variants_are_rejected(cart_data) -> None:
    client = TestClient(create_app())

    inactive = client.post(
        f"{BASE_URL}/validate",
        json={"items": [{"variant_id": cart_data["inactive"], "quantity": 1}]},
    )
    archived = client.post(
        f"{BASE_URL}/validate",
        json={"items": [{"variant_id": cart_data["archived"], "quantity": 1}]},
    )
    unknown = client.post(
        f"{BASE_URL}/validate",
        json={"items": [{"variant_id": str(uuid.uuid4()), "quantity": 1}]},
    )

    assert inactive.json()["error"]["details"]["items"][0]["code"] == "VARIANT_UNAVAILABLE"
    assert archived.json()["error"]["details"]["items"][0]["code"] == "VARIANT_UNAVAILABLE"
    assert unknown.json()["error"]["details"]["items"][0]["code"] == "VARIANT_NOT_FOUND"


def test_invalid_payload_is_rejected(cart_data) -> None:
    client = TestClient(create_app())

    zero = client.post(
        f"{BASE_URL}/validate",
        json={"items": [{"variant_id": cart_data["active"], "quantity": 0}]},
    )
    empty = client.post(f"{BASE_URL}/validate", json={"items": []})

    assert zero.status_code == 422
    assert empty.status_code == 422


def test_coupon_is_applied_by_backend(cart_data) -> None:
    with SessionLocal() as db:
        db.add(
            Coupon(
                id=uuid.uuid4(),
                code="DEZ",
                discount_type="percentual",
                percent_basis_points=1000,
                min_subtotal_cents=0,
                used_count=0,
                is_active=True,
            )
        )
        db.commit()
    client = TestClient(create_app())

    response = client.post(
        f"{BASE_URL}/validate",
        json={
            "items": [{"variant_id": cart_data["active"], "quantity": 1}],
            "coupon_code": " dez ",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["subtotal_cents"] == 1990
    assert body["discount_cents"] == 199
    assert body["total_cents"] == 1791
    assert body["coupon_code"] == "DEZ"


def test_unknown_coupon_is_rejected(cart_data) -> None:
    client = TestClient(create_app())

    response = client.post(
        f"{BASE_URL}/validate",
        json={
            "items": [{"variant_id": cart_data["active"], "quantity": 1}],
            "coupon_code": "INEXISTENTE",
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COUPON_NOT_FOUND"

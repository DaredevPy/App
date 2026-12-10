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
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role as UserRole, User, UserSession

BASE_URL = "/api/v1/store/checkout"


def _release_fixture_resources(original_error: Exception | None) -> None:
    """Tenta limpar registros e tabelas sem mascarar a excecao original."""
    cleanup_error: Exception | None = None
    try:
        with SessionLocal() as db:
            try:
                db.query(AuditEvent).delete()
                db.query(OrderItem).delete()
                db.query(Order).delete()
                db.query(InventoryMovement).delete()
                db.query(Inventory).delete()
                db.query(Coupon).delete()
                db.query(ProductVariant).delete()
                db.query(Product).delete()
                db.query(Category).delete()
                db.query(UserSession).delete()
                db.query(User).delete()
                db.query(UserRole).delete()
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
def idempotency_checkout_data():
    try:
        Base.metadata.create_all(engine)
        variant_id = uuid.uuid4()
        with SessionLocal() as db:
            category = Category(id=uuid.uuid4(), name="Roupas", slug="roupas")
            product = Product(
                id=uuid.uuid4(), category_id=category.id, name="Camiseta"
            )
            variant = ProductVariant(
                id=variant_id,
                product_id=product.id,
                sku="IDEMPOTENCIA-M",
                price_cents=2500,
                size="M",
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
                    quantity=4,
                    low_stock_threshold=1,
                )
            )
            db.commit()
        yield str(variant_id)
    finally:
        active_error = sys.exc_info()[1]
        _release_fixture_resources(
            active_error if isinstance(active_error, Exception) else None
        )


def body(variant_id: str) -> dict[str, object]:
    return {
        "customer_name": "Cliente Teste",
        "customer_email": "cliente@example.com",
        "items": [{"variant_id": variant_id, "quantity": 2}],
        "coupon_code": "DEZ",
    }


def post_checkout(client: TestClient, payload: dict, key: str | None):
    headers = {"Idempotency-Key": key} if key is not None else {}
    return client.post(BASE_URL, json=payload, headers=headers)


def test_same_key_creates_one_order_and_debits_stock_once(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, key)
    second = post_checkout(client, payload, key)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] == second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        assert db.query(Order).one().idempotency_key == key
        assert db.query(Inventory).one().quantity == 2
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 1
        assert db.query(Coupon).one().used_count == 1


def test_second_send_with_same_key_returns_usable_token(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, key)
    second = post_checkout(client, payload, key)

    order_id = first.json()["order"]["id"]
    response = client.get(
        f"/api/v1/store/orders/{order_id}",
        headers={"X-Order-Token": second.json()["access_token"]},
    )

    assert response.status_code == 200
    assert response.json()["id"] == order_id


def test_different_keys_create_two_orders(idempotency_checkout_data) -> None:
    client = TestClient(create_app())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, str(uuid.uuid4()))
    second = post_checkout(client, payload, str(uuid.uuid4()))

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] != second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 2
        assert db.query(Inventory).one().quantity == 0
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 2


def test_without_key_keeps_current_behavior(idempotency_checkout_data) -> None:
    client = TestClient(create_app())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, None)
    second = post_checkout(client, payload, None)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] != second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 2
        assert db.query(Inventory).one().quantity == 0


def test_invalid_key_is_rejected(idempotency_checkout_data) -> None:
    client = TestClient(create_app())

    response = post_checkout(
        client, body(idempotency_checkout_data), "nao-e-um-uuid"
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_IDEMPOTENCY_KEY"
    with SessionLocal() as db:
        assert db.query(Order).count() == 0
        assert db.query(Inventory).one().quantity == 4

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
from app.models.stock_reservation import StockReservation
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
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
def checkout_data():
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
                sku="CAMISETA-M",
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


def body(variant_id: str, coupon: str | None = "DEZ") -> dict[str, object]:
    return {
        "customer_name": "Cliente Teste",
        "customer_email": "cliente@example.com",
        "items": [{"variant_id": variant_id, "quantity": 2}],
        "coupon_code": coupon,
    }


def test_checkout_is_public_and_returns_token(checkout_data) -> None:
    client = TestClient(create_app())

    response = client.post(BASE_URL, json=body(checkout_data))

    assert response.status_code == 201
    payload = response.json()
    assert payload["access_token"]
    assert payload["order"]["status"] == "aguardando_pagamento"
    assert payload["order"]["payment_method"] == "pix"
    assert payload["order"]["subtotal_cents"] == 5000
    assert payload["order"]["discount_cents"] == 500
    assert payload["order"]["total_cents"] == 4500
    assert payload["order"]["items"][0]["variant_sku"] == "CAMISETA-M"
    assert payload["order"]["reservation_expires_at"] is not None
    with SessionLocal() as db:
        # D-05: Pix reserva sem debitar fisico.
        assert db.query(Inventory).one().quantity == 4
        assert db.query(Coupon).one().used_count == 1
        order = db.query(Order).one()
        assert order.status == "aguardando_pagamento"
        assert order.payment_method == "pix"
        history = db.query(OrderStatusHistory).order_by(OrderStatusHistory.created_at).all()
        assert len(history) == 1
        assert history[0].from_status is None
        assert history[0].to_status == "aguardando_pagamento"
        assert history[0].actor_type == "system"


def test_checkout_rejects_invalid_customer(checkout_data) -> None:
    client = TestClient(create_app())
    payload = body(checkout_data)
    payload["customer_email"] = "invalido"

    response = client.post(BASE_URL, json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_EMAIL"


def test_checkout_rejects_unknown_coupon(checkout_data) -> None:
    client = TestClient(create_app())

    response = client.post(BASE_URL, json=body(checkout_data, "NAOEXISTE"))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COUPON_NOT_FOUND"


def test_checkout_rejects_insufficient_stock(checkout_data) -> None:
    client = TestClient(create_app())
    payload = body(checkout_data)
    payload["items"][0]["quantity"] = 99

    response = client.post(BASE_URL, json=payload)

    assert response.status_code == 409
    # Pre-check do carrinho rejeita por indisponibilidade; sem pedido/reserva parcial.
    assert response.json()["error"]["code"] == "CART_UNAVAILABLE"
    with SessionLocal() as db:
        assert db.query(Order).count() == 0


def test_visitor_can_query_order_with_token(checkout_data) -> None:
    client = TestClient(create_app())
    created = client.post(BASE_URL, json=body(checkout_data)).json()
    order_id = created["order"]["id"]
    token = created["access_token"]

    response = client.get(
        f"/api/v1/store/orders/{order_id}", headers={"X-Order-Token": token}
    )

    assert response.status_code == 200
    response_body = response.json()
    assert response_body["id"] == order_id
    assert response_body["status"] == "aguardando_pagamento"
    assert response_body["updated_at"]
    assert response_body["items"][0]["product_name"] == "Camiseta"
    assert "customer_email" not in response_body
    assert "customer_name" not in response_body
    assert "access_token" not in response_body
    assert "access_token_hash" not in response_body


def test_visitor_query_rejects_wrong_or_missing_token(checkout_data) -> None:
    client = TestClient(create_app())
    created = client.post(BASE_URL, json=body(checkout_data)).json()
    order_id = created["order"]["id"]

    wrong = client.get(
        f"/api/v1/store/orders/{order_id}", headers={"X-Order-Token": "errado"}
    )
    missing = client.get(f"/api/v1/store/orders/{order_id}")

    assert wrong.status_code == 404
    assert missing.status_code == 422



import sys
import uuid
from datetime import datetime, timedelta, timezone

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
from app.models.stock_reservation import StockReservation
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


@pytest.fixture
def idempotency_multi_variant_data():
    try:
        Base.metadata.create_all(engine)
        first_id = uuid.uuid4()
        second_id = uuid.uuid4()
        with SessionLocal() as db:
            category = Category(id=uuid.uuid4(), name="Roupas", slug="roupas")
            product = Product(
                id=uuid.uuid4(), category_id=category.id, name="Camiseta"
            )
            first = ProductVariant(
                id=first_id,
                product_id=product.id,
                sku="IDEMPOTENCIA-A",
                price_cents=2500,
                size="M",
            )
            second = ProductVariant(
                id=second_id,
                product_id=product.id,
                sku="IDEMPOTENCIA-B",
                price_cents=2500,
                size="G",
            )
            db.add_all([category, product, first, second])
            db.commit()
            db.add_all(
                [
                    Inventory(
                        id=uuid.uuid4(),
                        variant_id=first_id,
                        quantity=4,
                        low_stock_threshold=1,
                    ),
                    Inventory(
                        id=uuid.uuid4(),
                        variant_id=second_id,
                        quantity=4,
                        low_stock_threshold=1,
                    ),
                ]
            )
            db.commit()
        yield str(first_id), str(second_id)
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
    from app.models.stock_reservation import StockReservation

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
        # D-05: Pix reserva sem debitar fisico; replay nao duplica reserva.
        assert db.query(Inventory).one().quantity == 4
        assert db.query(StockReservation).count() == 1
        assert db.query(StockReservation).one().quantity == 2
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 0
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
    from app.models.stock_reservation import StockReservation

    client = TestClient(create_app())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, str(uuid.uuid4()))
    second = post_checkout(client, payload, str(uuid.uuid4()))

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] != second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 2
        # D-05: duas reservas ativas, fisico intacto, disponivel esgotado.
        assert db.query(Inventory).one().quantity == 4
        assert db.query(StockReservation).count() == 2
        assert sum(r.quantity for r in db.query(StockReservation).all()) == 4
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 0


def test_without_key_keeps_current_behavior(idempotency_checkout_data) -> None:
    from app.models.stock_reservation import StockReservation

    client = TestClient(create_app())
    payload = body(idempotency_checkout_data)

    first = post_checkout(client, payload, None)
    second = post_checkout(client, payload, None)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] != second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 2
        # D-05: sem chave, comportamento atual mantido (duas compras) mas com reserva.
        assert db.query(Inventory).one().quantity == 4
        assert db.query(StockReservation).count() == 2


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


def test_same_key_with_reordered_items_replays(
    idempotency_multi_variant_data,
) -> None:
    first_id, second_id = idempotency_multi_variant_data
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    first_payload = {
        "customer_name": "  Cliente Teste  ",
        "customer_email": "Cliente@Example.com",
        "items": [
            {"variant_id": first_id, "quantity": 1},
            {"variant_id": second_id, "quantity": 2},
        ],
        "coupon_code": None,
    }
    reordered_payload = {
        "customer_name": "Cliente Teste",
        "customer_email": "cliente@example.com",
        "items": [
            {"variant_id": second_id, "quantity": 2},
            {"variant_id": first_id, "quantity": 1},
        ],
        "coupon_code": None,
    }

    first = post_checkout(client, first_payload, key)
    second = post_checkout(client, reordered_payload, key)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["order"]["id"] == second.json()["order"]["id"]
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        order = db.query(Order).one()
        assert order.idempotency_payload_hash is not None
        assert len(order.idempotency_payload_hash) == 64
        assert all(
            char in "0123456789abcdef"
            for char in order.idempotency_payload_hash
        )
        # D-05: checkout reserva, nao debita fisico; replay nao duplica reserva.
        quantities = {
            row.variant_id: row.quantity for row in db.query(Inventory).all()
        }
        assert quantities[uuid.UUID(first_id)] == 4
        assert quantities[uuid.UUID(second_id)] == 4
        assert (
            db.query(InventoryMovement).filter_by(movement_type="saida").count()
            == 0
        )


def test_same_key_with_different_quantity_returns_conflict(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    original = body(idempotency_checkout_data)
    changed = body(idempotency_checkout_data)
    changed["items"] = [
        {"variant_id": idempotency_checkout_data, "quantity": 1}
    ]

    first = post_checkout(client, original, key)
    second = post_checkout(client, changed, key)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        # D-05: conflito nao cria segundo pedido nem reserva/debito extra.
        assert db.query(Inventory).one().quantity == 4
        assert (
            db.query(InventoryMovement).filter_by(movement_type="saida").count()
            == 0
        )
        assert db.query(Coupon).one().used_count == 1

    order_id = first.json()["order"]["id"]
    lookup = client.get(
        f"/api/v1/store/orders/{order_id}",
        headers={"X-Order-Token": first.json()["access_token"]},
    )
    assert lookup.status_code == 200


def test_same_key_with_different_email_returns_conflict(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    original = body(idempotency_checkout_data)
    changed = body(idempotency_checkout_data)
    changed["customer_email"] = "outro@example.com"

    first = post_checkout(client, original, key)
    second = post_checkout(client, changed, key)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        # D-05: conflito nao cria segundo pedido nem reserva/debito extra.
        assert db.query(Inventory).one().quantity == 4


def test_legacy_order_without_payload_hash_replays(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    with SessionLocal() as db:
        legacy = Order(
            id=uuid.uuid4(),
            customer_name="Cliente Antigo",
            customer_email="antigo@example.com",
            subtotal_cents=2500,
            discount_cents=0,
            total_cents=2500,
            coupon_code=None,
            idempotency_key=key,
            idempotency_payload_hash=None,
            access_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        )
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id

    response = post_checkout(client, body(idempotency_checkout_data), key)

    assert response.status_code == 201
    assert response.json()["order"]["id"] == str(legacy_id)
    assert response.json()["order"]["customer_name"] == "Cliente Antigo"
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        assert db.query(Inventory).one().quantity == 4
        assert db.query(InventoryMovement).count() == 0


def test_expired_key_clears_old_order_and_creates_new_purchase(
    idempotency_checkout_data,
) -> None:
    client = TestClient(create_app())
    key = str(uuid.uuid4())
    now = datetime.now(timezone.utc).replace(microsecond=0)
    old_created = now - timedelta(days=8)
    with SessionLocal() as db:
        old_order = Order(
            id=uuid.uuid4(),
            customer_name="Cliente Antigo",
            customer_email="antigo@example.com",
            subtotal_cents=2500,
            discount_cents=0,
            total_cents=2500,
            coupon_code=None,
            idempotency_key=key,
            idempotency_payload_hash="a" * 64,
            access_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
            created_at=old_created,
            updated_at=old_created,
        )
        db.add(old_order)
        db.commit()
        old_id = old_order.id

    response = post_checkout(client, body(idempotency_checkout_data), key)

    assert response.status_code == 201
    new_id = response.json()["order"]["id"]
    assert new_id != str(old_id)
    with SessionLocal() as db:
        old_order = db.get(Order, old_id)
        assert old_order.idempotency_key is None
        assert old_order.idempotency_payload_hash is None
        assert old_order.customer_name == "Cliente Antigo"
        assert old_order.total_cents == 2500
        assert old_order.updated_at.astimezone(timezone.utc) == old_created
        new_order = db.get(Order, uuid.UUID(new_id))
        assert new_order.idempotency_key == key
        assert new_order.idempotency_payload_hash is not None
        assert db.query(Order).count() == 2
        # D-05: novo checkout apos expiracao da chave cria reserva (sem debito).
        assert db.query(Inventory).one().quantity == 4
        from app.models.stock_reservation import StockReservation
        assert db.query(StockReservation).count() == 1
        assert (
            db.query(InventoryMovement).filter_by(movement_type="saida").count()
            == 0
        )

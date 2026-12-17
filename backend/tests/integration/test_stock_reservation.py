import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.exceptions import ApiError
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.stock_reservation import (
    RESERVATION_STATUS_ATIVA,
    RESERVATION_STATUS_CONVERTIDA,
    RESERVATION_STATUS_EXPIRADA,
    RESERVATION_STATUS_LIBERADA,
    StockReservation,
)
from app.schemas.order import CheckoutInput
from app.services.order import OrderService
from app.services.stock_reservation import StockReservationService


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
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_variant(db, *, sku: str, stock: int, price_cents: int = 1000):
    category = Category(id=uuid.uuid4(), name="Cat", slug=f"cat-{sku.lower()}")
    product = Product(id=uuid.uuid4(), category_id=category.id, name=f"Produto {sku}")
    variant = ProductVariant(
        id=uuid.uuid4(), product_id=product.id, sku=sku, price_cents=price_cents
    )
    db.add_all([category, product, variant])
    db.commit()
    db.add(
        Inventory(
            id=uuid.uuid4(), variant_id=variant.id, quantity=stock, low_stock_threshold=0
        )
    )
    db.commit()
    return variant.id


def checkout_payload(variant_id, *, quantity=1, payment_method="pix", email=None):
    return CheckoutInput(
        customer_name="Cliente",
        customer_email=email or f"c-{uuid.uuid4().hex[:8]}@example.com",
        items=[{"variant_id": variant_id, "quantity": quantity}],
        payment_method=payment_method,
    )


def test_pix_reserves_without_debiting_physical(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="PIX1", stock=5)
        result = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=2, payment_method="pix")
        )
        order_id = result.order.id
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 5  # fisico intacto
        reservations = db.query(StockReservation).all()
        assert len(reservations) == 1
        r = reservations[0]
        assert r.order_id == order_id
        assert r.status == RESERVATION_STATUS_ATIVA
        assert r.quantity == 2
        assert r.expires_at > datetime.now(timezone.utc)
        available = StockReservationService(db).available_quantity(variant_id)
        assert available == 3


def test_boleto_does_not_reserve_or_debit(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="BOL1", stock=5)
        result = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=2, payment_method="boleto")
        )
        assert result.order.payment_method == "boleto"
        assert result.order.reservation_expires_at is None
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 5
        assert db.query(StockReservation).count() == 0
        assert StockReservationService(db).available_quantity(variant_id) == 5


def test_second_purchase_of_last_reserved_unit_gets_409_then_passes_after_expiry(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="LAST1", stock=1)
        OrderService(db).checkout(checkout_payload(variant_id, quantity=1, payment_method="pix"))
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).checkout(checkout_payload(variant_id, quantity=1, payment_method="pix"))
        assert err.value.code in {"CART_UNAVAILABLE", "INSUFFICIENT_STOCK"}
        assert db.query(Order).count() == 1
    with SessionLocal() as db:
        r = db.query(StockReservation).one()
        r.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    with SessionLocal() as db:
        result = OrderService(db).checkout(checkout_payload(variant_id, quantity=1, payment_method="pix"))
        assert result.order.id is not None
    with SessionLocal() as db:
        assert db.query(Order).count() == 2
        statuses = {r.status for r in db.query(StockReservation).all()}
        assert RESERVATION_STATUS_ATIVA in statuses


def test_confirmation_converts_and_debits_once_repeat_does_not_debit(clean_db):
    actor_id = uuid.uuid4()
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="CONF1", stock=5)
        created = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=2, payment_method="pix")
        )
        order_id = created.order.id
    with SessionLocal() as db:
        order = OrderService(db).transition_status(
            order_id,
            "pagamento_confirmado",
            actor_id=actor_id,
            actor_email="admin@example.com",
        )
        assert order.status == "pagamento_confirmado"
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 3
        r = db.query(StockReservation).one()
        assert r.status == RESERVATION_STATUS_CONVERTIDA
        movements = db.query(InventoryMovement).filter_by(movement_type="saida").all()
        assert len(movements) == 1
        assert movements[0].quantity == 2
    # repetir confirmacao nao e transicao valida (D-11); nao deve haver debito extra
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).transition_status(
                order_id,
                "pagamento_confirmado",
                actor_id=actor_id,
                actor_email="admin@example.com",
            )
        assert err.value.code == "INVALID_STATUS_TRANSITION"
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 3
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 1


def test_cancel_releases_reservation_and_new_purchase_passes(clean_db):
    actor_id = uuid.uuid4()
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="CANC1", stock=1)
        created = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=1, payment_method="pix")
        )
        order_id = created.order.id
    with SessionLocal() as db:
        order = OrderService(db).transition_status(
            order_id, "cancelado", actor_id=actor_id, actor_email="admin@example.com"
        )
        assert order.status == "cancelado"
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 1
        r = db.query(StockReservation).one()
        assert r.status == RESERVATION_STATUS_LIBERADA
        assert StockReservationService(db).available_quantity(variant_id) == 1
    with SessionLocal() as db:
        result = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=1, payment_method="pix")
        )
        assert result.order.id != order_id


def test_extension_once_only_with_payment_started(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="EXT1", stock=2)
        created = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=1, payment_method="pix")
        )
        order_id = created.order.id
    with SessionLocal() as db:
        svc = StockReservationService(db)
        with pytest.raises(ApiError) as err:
            svc.extend_for_payment_started(order_id)
        assert err.value.code == "PAYMENT_NOT_STARTED"
    with SessionLocal() as db:
        svc = StockReservationService(db)
        marked = svc.mark_payment_started(order_id)
        assert marked == 1
        db.commit()
    with SessionLocal() as db:
        svc = StockReservationService(db)
        r = db.query(StockReservation).one()
        before = r.expires_at
        extended = svc.extend_for_payment_started(order_id)
        assert extended == 1
        db.commit()
    with SessionLocal() as db:
        r = db.query(StockReservation).one()
        assert r.extended_at is not None
        assert r.expires_at > before
        delta = r.expires_at - before
        assert timedelta(minutes=14) < delta < timedelta(minutes=16)
    with SessionLocal() as db:
        svc = StockReservationService(db)
        with pytest.raises(ApiError) as err:
            svc.extend_for_payment_started(order_id)
        assert err.value.code == "RESERVATION_ALREADY_EXTENDED"
    # reserva expirada nao prorroga
    with SessionLocal() as db:
        variant2 = seed_variant(db, sku="EXT2", stock=1)
        created2 = OrderService(db).checkout(
            checkout_payload(variant2, quantity=1, payment_method="pix")
        )
        order2 = created2.order.id
    with SessionLocal() as db:
        svc = StockReservationService(db)
        svc.mark_payment_started(order2)
        r = db.query(StockReservation).filter_by(order_id=order2).one()
        r.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    with SessionLocal() as db:
        svc = StockReservationService(db)
        with pytest.raises(ApiError) as err:
            svc.extend_for_payment_started(order2)
        assert err.value.code == "RESERVATION_NOT_EXTENDABLE"


def test_replay_idempotent_does_not_duplicate_reservation_and_conflict_has_no_side_effect(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="IDEMR1", stock=5)
    key = str(uuid.uuid4())
    payload = CheckoutInput(
        customer_name="Cliente",
        customer_email="c@example.com",
        items=[{"variant_id": variant_id, "quantity": 2}],
        payment_method="pix",
    )
    with SessionLocal() as db:
        r1 = OrderService(db).checkout(payload, idempotency_key=key)
    with SessionLocal() as db:
        r2 = OrderService(db).checkout(payload, idempotency_key=key)
    assert r1.order.id == r2.order.id
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        assert db.query(StockReservation).count() == 1
        assert db.query(Inventory).one().quantity == 5
    bad = CheckoutInput(
        customer_name="Cliente",
        customer_email="c@example.com",
        items=[{"variant_id": variant_id, "quantity": 1}],
        payment_method="pix",
    )
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).checkout(bad, idempotency_key=key)
        assert err.value.code == "IDEMPOTENCY_KEY_REUSED"
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        assert db.query(StockReservation).count() == 1
        assert db.query(StockReservation).one().quantity == 2
        assert db.query(Inventory).one().quantity == 5


def test_real_concurrency_two_checkouts_last_unit_one_reserves_other_409(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="RACE1", stock=1)

    def run(idx):
        with SessionLocal() as db:
            return OrderService(db).checkout(
                checkout_payload(variant_id, quantity=1, payment_method="pix", email=f"r{idx}@example.com")
            )

    with ThreadPoolExecutor(max_workers=2) as ex:
        futures = [ex.submit(run, i) for i in (1, 2)]
        outcomes = []
        for f in as_completed(futures):
            try:
                outcomes.append(f.result())
            except Exception as e:
                outcomes.append(e)

    successes = [o for o in outcomes if not isinstance(o, Exception)]
    failures = [o for o in outcomes if isinstance(o, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert getattr(failures[0], "code", None) in {"INSUFFICIENT_STOCK", "CART_UNAVAILABLE"}
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 1  # fisico intacto
        assert inv.quantity >= 0
        reservations = db.query(StockReservation).all()
        assert len(reservations) == 1
        assert reservations[0].status == RESERVATION_STATUS_ATIVA
        assert reservations[0].quantity == 1
        # disponivel nunca negativo
        available = StockReservationService(db).available_quantity(variant_id)
        assert available == 0


def test_cart_two_items_one_does_not_fit_rolls_back_all(clean_db):
    with SessionLocal() as db:
        v1 = seed_variant(db, sku="CART1", stock=5)
        v2 = seed_variant(db, sku="CART2", stock=1)
    payload = CheckoutInput(
        customer_name="Cliente",
        customer_email="c@example.com",
        items=[
            {"variant_id": v1, "quantity": 2},
            {"variant_id": v2, "quantity": 2},  # nao cabe
        ],
        payment_method="pix",
    )
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).checkout(payload)
        assert err.value.code in {"CART_UNAVAILABLE", "INSUFFICIENT_STOCK"}
    with SessionLocal() as db:
        assert db.query(Order).count() == 0
        assert db.query(OrderItem).count() == 0
        assert db.query(StockReservation).count() == 0
        invs = {str(i.variant_id): i.quantity for i in db.query(Inventory).all()}
        assert invs[str(v1)] == 5
        assert invs[str(v2)] == 1


def test_boleto_confirmed_without_reservation_debits_available(clean_db):
    actor_id = uuid.uuid4()
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="BOLC1", stock=5)
        created = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=2, payment_method="boleto")
        )
        order_id = created.order.id
    with SessionLocal() as db:
        assert db.query(StockReservation).count() == 0
    with SessionLocal() as db:
        order = OrderService(db).transition_status(
            order_id, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
        )
        assert order.status == "pagamento_confirmado"
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 3
        movements = db.query(InventoryMovement).filter_by(movement_type="saida").all()
        assert len(movements) == 1
        assert movements[0].notes == f"confirmacao_pagamento_sem_reserva order={order_id}"


def test_boleto_confirmed_without_stock_fails_without_side_effect(clean_db):
    actor_id = uuid.uuid4()
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="BOLX1", stock=1)
        created = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=1, payment_method="boleto")
        )
        order_id = created.order.id
        created2 = OrderService(db).checkout(
            checkout_payload(variant_id, quantity=1, payment_method="pix", email="other@example.com")
        )
        order2 = created2.order.id
    with SessionLocal() as db:
        OrderService(db).transition_status(
            order2, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
        )
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 0
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).transition_status(
                order_id, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
            )
        assert err.value.code == "INSUFFICIENT_STOCK"
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        assert order.status == "aguardando_pagamento"
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 0
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 1
        h = db.query(OrderStatusHistory).filter_by(order_id=order_id).all()
        assert len(h) == 1  # so o inicial

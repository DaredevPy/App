import uuid

import pytest

from app.core.exceptions import ApiError
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.coupon import Coupon
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.stock_reservation import StockReservation
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.repositories.order import OrderRepository
from app.schemas.order import CheckoutInput
from app.services.order import OrderService


def seed(db_session, stock: int = 5) -> uuid.UUID:
    variant_id = uuid.uuid4()
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Camiseta")
    variant = ProductVariant(
        id=variant_id,
        product_id=product.id,
        sku="CAMISETA-P",
        price_cents=1990,
        color="Azul",
        size="P",
    )
    db_session.add_all(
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
    db_session.commit()
    db_session.add(
        Inventory(
            id=uuid.uuid4(),
            variant_id=variant_id,
            quantity=stock,
            low_stock_threshold=1,
        )
    )
    db_session.commit()
    return variant_id


def payload(variant_id: uuid.UUID, quantity: int = 1, coupon: str | None = "DEZ"):
    return CheckoutInput(
        customer_name="Cliente Teste",
        customer_email="Cliente@Example.com",
        items=[{"variant_id": variant_id, "quantity": quantity}],
        coupon_code=coupon,
    )


def test_checkout_persists_snapshot_and_reserves_stock_without_debit(db_session) -> None:
    variant_id = seed(db_session)

    result = OrderService(db_session).checkout(payload(variant_id, 2))

    order = db_session.get(Order, result.order.id)
    assert order.customer_email == "cliente@example.com"
    assert order.status == "aguardando_pagamento"
    assert order.payment_method == "pix"
    assert order.subtotal_cents == 3980
    assert order.discount_cents == 398
    assert order.total_cents == 3582
    assert order.coupon_code == "DEZ"
    items = OrderRepository(db_session).list_items(order.id)
    assert len(items) == 1
    assert items[0].product_name == "Camiseta"
    assert items[0].variant_sku == "CAMISETA-P"
    assert items[0].unit_price_cents == 1990
    # D-05: Pix reserva sem debitar fisico.
    assert db_session.query(Inventory).one().quantity == 5
    reservations = db_session.query(StockReservation).all()
    assert len(reservations) == 1
    assert reservations[0].quantity == 2
    assert reservations[0].status == "ativa"
    coupon = db_session.query(Coupon).filter_by(code="DEZ").one()
    assert coupon.used_count == 1
    assert db_session.query(AuditEvent).filter_by(event_type="ORDER_CREATED").count() == 1
    history = db_session.query(OrderStatusHistory).filter_by(order_id=order.id).all()
    assert len(history) == 1
    assert history[0].from_status is None
    assert history[0].to_status == "aguardando_pagamento"
    assert history[0].actor_type == "system"
    assert result.access_token


def test_checkout_rolls_back_when_stock_is_insufficient(db_session) -> None:
    variant_id = seed(db_session, stock=1)

    with pytest.raises(ApiError) as error:
        OrderService(db_session).checkout(payload(variant_id, 2, coupon=None))

    assert error.value.code == "CART_UNAVAILABLE"
    assert error.value.details["items"][0]["code"] == "INSUFFICIENT_STOCK"
    assert db_session.query(Order).count() == 0
    assert db_session.query(Inventory).one().quantity == 1
    assert db_session.query(Coupon).one().used_count == 0
    assert db_session.query(OrderStatusHistory).count() == 0


def test_checkout_rejects_unknown_coupon_without_side_effects(db_session) -> None:
    variant_id = seed(db_session)

    with pytest.raises(ApiError) as error:
        OrderService(db_session).checkout(payload(variant_id, 1, coupon="NAOEXISTE"))

    assert error.value.code == "COUPON_NOT_FOUND"
    assert db_session.query(Order).count() == 0
    assert db_session.query(Inventory).one().quantity == 5
    assert db_session.query(OrderStatusHistory).count() == 0

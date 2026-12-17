import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.category import Category
from app.models.order import Order
from app.models.stock_reservation import StockReservation
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.product_variant import ProductVariant


def seed_catalog(db_session) -> tuple[uuid.UUID, uuid.UUID]:
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
    variant = ProductVariant(
        id=uuid.uuid4(), product_id=product.id, sku="SKU-1", price_cents=1000
    )
    db_session.add_all([category, product, variant])
    db_session.commit()
    return product.id, variant.id


def test_order_stores_snapshot(db_session) -> None:
    product_id, variant_id = seed_catalog(db_session)
    order = Order(
        id=uuid.uuid4(),
        customer_name="Cliente",
        customer_email="cliente@example.com",
        status="aguardando_pagamento",
        subtotal_cents=2000,
        discount_cents=200,
        total_cents=1800,
        coupon_code="DEZ",
        access_token_hash="a" * 64,
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            id=uuid.uuid4(),
            order_id=order.id,
            product_id=product_id,
            variant_id=variant_id,
            product_name="Produto",
            variant_sku="SKU-1",
            color="Azul",
            size="P",
            unit_price_cents=1000,
            quantity=2,
            line_total_cents=2000,
        )
    )
    db_session.commit()

    saved = db_session.get(Order, order.id)
    item = db_session.query(OrderItem).filter_by(order_id=order.id).one()
    assert saved.total_cents == 1800
    assert saved.status == "aguardando_pagamento"
    assert item.product_name == "Produto"
    assert item.unit_price_cents == 1000


def test_access_token_hash_is_unique(db_session) -> None:
    db_session.add_all(
        [
            Order(
                id=uuid.uuid4(),
                customer_name="A",
                customer_email="a@example.com",
                status="aguardando_pagamento",
                subtotal_cents=0,
                discount_cents=0,
                total_cents=0,
                access_token_hash="b" * 64,
            ),
            Order(
                id=uuid.uuid4(),
                customer_name="B",
                customer_email="b@example.com",
                status="aguardando_pagamento",
                subtotal_cents=0,
                discount_cents=0,
                total_cents=0,
                access_token_hash="b" * 64,
            ),
        ]
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

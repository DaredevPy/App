import uuid

import pytest

from app.core.exceptions import ApiError
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.order import Order
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.schemas.order import CheckoutInput
from app.services.order import OrderService


def seed(db_session, stock: int = 4) -> uuid.UUID:
    variant_id = uuid.uuid4()
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Camiseta")
    variant = ProductVariant(
        id=variant_id,
        product_id=product.id,
        sku="IDEMPOTENCIA-P",
        price_cents=2500,
        size="P",
    )
    db_session.add_all([category, product, variant])
    db_session.commit()
    db_session.add(
        Inventory(
            id=uuid.uuid4(),
            variant_id=variant_id,
            quantity=stock,
            low_stock_threshold=0,
        )
    )
    db_session.commit()
    return variant_id


def payload(variant_id: uuid.UUID) -> CheckoutInput:
    return CheckoutInput(
        customer_name="Cliente Teste",
        customer_email="cliente@example.com",
        items=[{"variant_id": variant_id, "quantity": 2}],
    )


class RacingOrderService(OrderService):
    """Simula a corrida: a primeira busca nao ve o pedido concorrente."""

    def __init__(self, db) -> None:
        super().__init__(db)
        self.lookups = 0

    def _find_by_idempotency_key(self, key: str) -> Order | None:
        self.lookups += 1
        if self.lookups == 1:
            return None
        return super()._find_by_idempotency_key(key)


def test_duplicate_insert_falls_back_to_existing_order(db_session) -> None:
    variant_id = seed(db_session)
    key = str(uuid.uuid4())
    existing = Order(
        id=uuid.uuid4(),
        customer_name="Cliente Original",
        customer_email="original@example.com",
        subtotal_cents=5000,
        discount_cents=0,
        total_cents=5000,
        coupon_code=None,
        idempotency_key=key,
        access_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
    )
    db_session.add(existing)
    db_session.commit()
    existing_id = existing.id

    result = RacingOrderService(db_session).checkout(
        payload(variant_id), idempotency_key=key
    )

    assert result.order.id == existing_id
    db_session.expire_all()
    assert db_session.query(Order).count() == 1
    assert db_session.query(Inventory).one().quantity == 4


def test_duplicate_insert_with_mismatched_hash_returns_conflict(
    db_session,
) -> None:
    variant_id = seed(db_session)
    key = str(uuid.uuid4())
    original_token_hash = uuid.uuid4().hex + uuid.uuid4().hex
    existing = Order(
        id=uuid.uuid4(),
        customer_name="Cliente Original",
        customer_email="original@example.com",
        subtotal_cents=5000,
        discount_cents=0,
        total_cents=5000,
        coupon_code=None,
        idempotency_key=key,
        idempotency_payload_hash="0" * 64,
        access_token_hash=original_token_hash,
    )
    db_session.add(existing)
    db_session.commit()
    existing_id = existing.id

    with pytest.raises(ApiError) as excinfo:
        RacingOrderService(db_session).checkout(
            payload(variant_id), idempotency_key=key
        )

    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "IDEMPOTENCY_KEY_REUSED"
    db_session.expire_all()
    assert db_session.query(Order).count() == 1
    assert db_session.get(Order, existing_id).access_token_hash == original_token_hash
    assert db_session.query(Inventory).one().quantity == 4

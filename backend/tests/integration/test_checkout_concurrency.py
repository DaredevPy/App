import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

import pytest
from sqlalchemy import select

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.order import Order
from app.models.stock_reservation import StockReservation
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.schemas.order import CheckoutInput
from app.services.order import OrderService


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
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_last_unit(clean_db) -> uuid.UUID:
    variant_id = uuid.uuid4()
    with SessionLocal() as db:
        category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id,
            product_id=product.id,
            sku="CONCORRENCIA-P",
            price_cents=1000,
        )
        db.add_all(
            [
                category,
                product,
                variant,
            ]
        )
        db.commit()
        db.add(
            Inventory(
                id=uuid.uuid4(),
                variant_id=variant_id,
                quantity=1,
                low_stock_threshold=0,
            )
        )
        db.commit()
    return variant_id


def run_checkout(variant_id: uuid.UUID, index: int):
    with SessionLocal() as db:
        payload = CheckoutInput(
            customer_name=f"Cliente {index}",
            customer_email=f"cliente{index}@example.com",
            items=[{"variant_id": variant_id, "quantity": 1}],
        )
        return OrderService(db).checkout(payload)


def test_simultaneous_checkouts_do_not_oversell_last_unit(clean_db) -> None:
    """D-05: disputa de ultima unidade reserva (nao debita fisico no checkout).
    Um reserva, outro recebe 409; uma unica reserva ativa; fisico intacto."""
    variant_id = seed_last_unit(clean_db)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(run_checkout, variant_id, index) for index in (1, 2)]
        outcomes = []
        for future in as_completed(futures):
            try:
                outcomes.append(future.result())
            except Exception as error:
                outcomes.append(error)

    successes = [item for item in outcomes if not isinstance(item, Exception)]
    failures = [item for item in outcomes if isinstance(item, Exception)]
    assert len(successes) == 1
    assert len(failures) == 1
    with SessionLocal() as db:
        inventory = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inventory.quantity == 1  # fisico intacto no checkout
        assert db.query(Order).count() == 1
        assert db.query(OrderItem).count() == 1
        reservations = db.query(StockReservation).all()
        assert len(reservations) == 1
        assert reservations[0].status == "ativa"
        assert reservations[0].quantity == 1
        assert db.query(InventoryMovement).filter_by(movement_type="saida").count() == 0

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ApiError
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.stock_reservation import StockReservation
from app.models.inventory_movement import InventoryMovement
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.repositories.inventory import InventoryRepository
from app.services.inventory import InventoryService


def seed_variant(db_session) -> uuid.UUID:
    variant_id = uuid.uuid4()
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
    variant = ProductVariant(
        id=variant_id, product_id=product.id, sku="ESTOQUE-1", price_cents=1000
    )
    db_session.add_all([category, product, variant])
    db_session.commit()
    return variant_id


def test_inventory_is_unique_per_variant(db_session) -> None:
    variant_id = seed_variant(db_session)
    db_session.add_all(
        [
            Inventory(id=uuid.uuid4(), variant_id=variant_id, quantity=1),
            Inventory(id=uuid.uuid4(), variant_id=variant_id, quantity=2),
        ]
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_initialize_records_movement(db_session) -> None:
    variant_id = seed_variant(db_session)

    record = InventoryService(db_session).initialize(
        variant_id,
        5,
        2,
        actor_id=uuid.uuid4(),
        actor_email="admin@example.com",
    )

    assert record.quantity == 5
    assert record.low_stock_threshold == 2
    movements = InventoryRepository(db_session).list_movements(record.id)
    assert len(movements) == 1
    assert movements[0].movement_type == "entrada_inicial"
    assert movements[0].quantity == 5


def test_initialize_rejects_duplicate_and_unknown_variant(db_session) -> None:
    variant_id = seed_variant(db_session)
    service = InventoryService(db_session)
    service.initialize(
        variant_id, 1, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
    )

    with pytest.raises(ApiError) as duplicated:
        service.initialize(
            variant_id, 2, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
        )
    with pytest.raises(ApiError) as missing:
        service.initialize(
            uuid.uuid4(), 1, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
        )

    assert duplicated.value.code == "INVENTORY_EXISTS"
    assert missing.value.code == "VARIANT_NOT_FOUND"


def test_manual_movements_update_quantity_and_history(db_session) -> None:
    variant_id = seed_variant(db_session)
    service = InventoryService(db_session)
    record = service.initialize(
        variant_id, 10, 2, actor_id=uuid.uuid4(), actor_email="admin@example.com"
    )

    after_entry = service.record_movement(
        record.id,
        "entrada",
        3,
        "reposicao",
        actor_id=uuid.uuid4(),
        actor_email="admin@example.com",
    )
    entry_quantity = after_entry.quantity
    after_loss = service.record_movement(
        record.id,
        "perda",
        2,
        "avaria",
        actor_id=uuid.uuid4(),
        actor_email="admin@example.com",
    )

    assert entry_quantity == 13
    assert after_loss.quantity == 11
    movements = InventoryRepository(db_session).list_movements(record.id)
    assert [movement.movement_type for movement in movements] == [
        "entrada_inicial",
        "entrada",
        "perda",
    ]


def test_manual_movement_rejects_insufficient_stock(db_session) -> None:
    variant_id = seed_variant(db_session)
    service = InventoryService(db_session)
    record = service.initialize(
        variant_id, 1, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
    )

    with pytest.raises(ApiError) as insufficient:
        service.record_movement(
            record.id,
            "saida",
            2,
            None,
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )

    assert insufficient.value.code == "INSUFFICIENT_STOCK"


def test_atomic_debit_consumes_last_unit_once(db_session) -> None:
    variant_id = seed_variant(db_session)
    service = InventoryService(db_session)
    service.initialize(
        variant_id, 1, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
    )

    debited = service.debit(variant_id, 1)
    with pytest.raises(ApiError) as second_debit:
        service.debit(variant_id, 1)

    assert debited.quantity == 0
    assert second_debit.value.code == "INSUFFICIENT_STOCK"
    movements = InventoryRepository(db_session).list_movements(debited.id)
    assert len(movements) == 2
    assert movements[1].movement_type == "saida"
    assert movements[1].notes == "baixa automatica"


def test_debit_rejects_invalid_quantity_and_missing_variant(db_session) -> None:
    variant_id = seed_variant(db_session)
    service = InventoryService(db_session)
    service.initialize(
        variant_id, 1, 0, actor_id=uuid.uuid4(), actor_email="admin@example.com"
    )

    with pytest.raises(ApiError) as invalid:
        service.debit(variant_id, 0)
    with pytest.raises(ApiError) as missing:
        service.debit(uuid.uuid4(), 1)

    assert invalid.value.code == "INVALID_QUANTITY"
    assert missing.value.code == "INVENTORY_NOT_FOUND"

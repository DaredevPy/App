import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.product import Product
from app.models.product_variant import ProductVariant


class InventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Inventory]:
        return list(self.db.scalars(select(Inventory).order_by(Inventory.created_at)))

    def get_by_id(self, inventory_id: uuid.UUID) -> Inventory | None:
        return self.db.get(Inventory, inventory_id)

    def get_by_variant(self, variant_id: uuid.UUID) -> Inventory | None:
        return self.db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))

    def get_by_variant_for_update(self, variant_id: uuid.UUID) -> Inventory | None:
        return self.db.scalar(
            select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
        )

    def add(self, inventory: Inventory) -> Inventory:
        self.db.add(inventory)
        self.db.flush()
        return inventory

    def add_movement(self, movement: InventoryMovement) -> InventoryMovement:
        self.db.add(movement)
        self.db.flush()
        return movement

    def list_movements(self, inventory_id: uuid.UUID) -> list[InventoryMovement]:
        statement = (
            select(InventoryMovement)
            .where(InventoryMovement.inventory_id == inventory_id)
            .order_by(InventoryMovement.created_at)
        )
        return list(self.db.scalars(statement))

    def list_low_stock(self):
        statement = (
            select(Inventory, ProductVariant, Product)
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(
                Inventory.quantity <= Inventory.low_stock_threshold,
                ProductVariant.is_active.is_(True),
                Product.status == "ativo",
            )
            .order_by(Inventory.quantity, Product.name)
        )
        return list(self.db.execute(statement))

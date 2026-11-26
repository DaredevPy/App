import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product_variant import ProductVariant


class ProductVariantRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_product(
        self, product_id: uuid.UUID, *, include_inactive: bool = False
    ) -> list[ProductVariant]:
        statement = select(ProductVariant).where(ProductVariant.product_id == product_id)
        if not include_inactive:
            statement = statement.where(ProductVariant.is_active.is_(True))
        return list(self.db.scalars(statement.order_by(ProductVariant.sku)))

    def get_by_id(self, variant_id: uuid.UUID) -> ProductVariant | None:
        return self.db.get(ProductVariant, variant_id)

    def get_by_sku(self, sku: str) -> ProductVariant | None:
        return self.db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))

    def add(self, variant: ProductVariant) -> ProductVariant:
        self.db.add(variant)
        self.db.flush()
        return variant

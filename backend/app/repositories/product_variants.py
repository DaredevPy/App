import uuid

from sqlalchemy import func, or_, select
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

    def list_filtered(
        self,
        product_id: uuid.UUID,
        *,
        include_inactive: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[ProductVariant], int]:
        statement = select(ProductVariant).where(ProductVariant.product_id == product_id)
        count_statement = (
            select(func.count())
            .select_from(ProductVariant)
            .where(ProductVariant.product_id == product_id)
        )
        if not include_inactive:
            statement = statement.where(ProductVariant.is_active.is_(True))
            count_statement = count_statement.where(ProductVariant.is_active.is_(True))
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            condition = or_(
                ProductVariant.sku.ilike(pattern),
                ProductVariant.color.ilike(pattern),
                ProductVariant.size.ilike(pattern),
            )
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        total = self.db.scalar(count_statement) or 0
        variants = list(
            self.db.scalars(
                statement
                .order_by(ProductVariant.sku)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return variants, total

    def get_by_id(self, variant_id: uuid.UUID) -> ProductVariant | None:
        return self.db.get(ProductVariant, variant_id)

    def get_by_sku(self, sku: str) -> ProductVariant | None:
        return self.db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))

    def add(self, variant: ProductVariant) -> ProductVariant:
        self.db.add(variant)
        self.db.flush()
        return variant

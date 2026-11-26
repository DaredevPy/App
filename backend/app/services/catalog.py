import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.category import Category
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.repositories.categories import CategoryRepository
from app.repositories.product_variants import ProductVariantRepository
from app.repositories.products import ProductRepository


class CatalogService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.variants = ProductVariantRepository(db)
        self.categories = CategoryRepository(db)

    def list_categories(self) -> list[Category]:
        return self.categories.list_all()

    def list_products(
        self,
        *,
        category_id: uuid.UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> tuple[list[Product], int]:
        statement = select(Product).where(Product.status == "ativo")
        if category_id is not None:
            statement = statement.where(Product.category_id == category_id)
        if search:
            statement = statement.where(Product.name.ilike(f"%{search}%"))
        statement = statement.where(
            exists(
                select(ProductVariant.id).where(
                    ProductVariant.product_id == Product.id,
                    ProductVariant.is_active.is_(True),
                )
            )
        )

        total = self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0
        products = self.db.scalars(
            statement.order_by(Product.name)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(products), total

    def list_variants(self, product_id: uuid.UUID) -> list[ProductVariant]:
        return self.variants.list_by_product(product_id)

    def get_product(self, product_id: uuid.UUID) -> tuple[Product, list[ProductVariant]]:
        product = self.products.get_by_id(product_id)
        if product is None or product.status != "ativo":
            raise ApiError(
                status_code=404,
                code="PRODUCT_NOT_FOUND",
                message="Produto nao encontrado.",
            )
        variants = self.variants.list_by_product(product_id)
        if not variants:
            raise ApiError(
                status_code=404,
                code="PRODUCT_UNAVAILABLE",
                message="Produto sem variacoes disponiveis.",
            )
        return product, variants

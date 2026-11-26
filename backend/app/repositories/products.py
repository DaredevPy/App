import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.product import Product


class ProductRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(
        self,
        *,
        category_id: uuid.UUID | None = None,
        status: str | None = None,
        include_archived: bool = False,
    ) -> list[Product]:
        statement = select(Product)
        if category_id is not None:
            statement = statement.where(Product.category_id == category_id)
        if status is not None:
            statement = statement.where(Product.status == status)
        elif not include_archived:
            statement = statement.where(Product.status != "arquivado")
        return list(self.db.scalars(statement.order_by(Product.name)))

    def list_filtered(
        self,
        *,
        category_id: uuid.UUID | None,
        status: str | None,
        include_archived: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[Product], int]:
        statement = select(Product)
        count_statement = select(func.count()).select_from(Product)
        if category_id is not None:
            statement = statement.where(Product.category_id == category_id)
            count_statement = count_statement.where(Product.category_id == category_id)
        if status is not None:
            statement = statement.where(Product.status == status)
            count_statement = count_statement.where(Product.status == status)
        elif not include_archived:
            statement = statement.where(Product.status != "arquivado")
            count_statement = count_statement.where(Product.status != "arquivado")
        if search and search.strip():
            condition = Product.name.ilike(f"%{search.strip()}%")
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        total = self.db.scalar(count_statement) or 0
        products = list(
            self.db.scalars(
                statement
                .order_by(Product.name)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return products, total

    def get_by_id(self, product_id: uuid.UUID) -> Product | None:
        return self.db.get(Product, product_id)

    def add(self, product: Product) -> Product:
        self.db.add(product)
        self.db.flush()
        return product

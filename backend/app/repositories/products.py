import uuid

from sqlalchemy import select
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

    def get_by_id(self, product_id: uuid.UUID) -> Product | None:
        return self.db.get(Product, product_id)

    def add(self, product: Product) -> Product:
        self.db.add(product)
        self.db.flush()
        return product

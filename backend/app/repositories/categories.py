import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self, *, include_inactive: bool = False) -> list[Category]:
        statement = select(Category)
        if not include_inactive:
            statement = statement.where(Category.is_active.is_(True))
        statement = statement.order_by(Category.name)
        return list(self.db.scalars(statement))

    def get_by_id(self, category_id: uuid.UUID) -> Category | None:
        return self.db.get(Category, category_id)

    def get_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def add(self, category: Category) -> Category:
        self.db.add(category)
        self.db.flush()
        return category

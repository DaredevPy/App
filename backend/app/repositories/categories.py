import uuid

from sqlalchemy import func, select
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

    def list_filtered(
        self,
        *,
        include_inactive: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[Category], int]:
        statement = select(Category)
        count_statement = select(func.count()).select_from(Category)
        if not include_inactive:
            statement = statement.where(Category.is_active.is_(True))
            count_statement = count_statement.where(Category.is_active.is_(True))
        if search and search.strip():
            condition = Category.name.ilike(f"%{search.strip()}%")
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        total = self.db.scalar(count_statement) or 0
        categories = list(
            self.db.scalars(
                statement
                .order_by(Category.name)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return categories, total

    def get_by_id(self, category_id: uuid.UUID) -> Category | None:
        return self.db.get(Category, category_id)

    def get_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def add(self, category: Category) -> Category:
        self.db.add(category)
        self.db.flush()
        return category

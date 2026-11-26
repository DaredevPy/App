import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ApiError
from app.models.category import Category
from app.repositories.categories import CategoryRepository
from app.services.categories import CategoryService


def test_slug_is_unique(db_session) -> None:
    first = Category(id=uuid.uuid4(), name="Bebidas", slug="bebidas")
    second = Category(id=uuid.uuid4(), name="Bebidas", slug="bebidas")
    db_session.add_all([first, second])

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_repository_lists_only_active_categories(db_session) -> None:
    active = Category(id=uuid.uuid4(), name="Ativas", slug="ativas", is_active=True)
    inactive = Category(id=uuid.uuid4(), name="Inativas", slug="inativas", is_active=False)
    db_session.add_all([active, inactive])
    db_session.commit()

    categories = CategoryRepository(db_session)

    assert [category.slug for category in categories.list_all()] == ["ativas"]
    assert len(categories.list_all(include_inactive=True)) == 2


def test_service_rejects_duplicate_slug(db_session) -> None:
    db_session.add(Category(id=uuid.uuid4(), name="Congelados", slug="congelados"))
    db_session.commit()

    with pytest.raises(ApiError) as error:
        CategoryService(db_session).create(
            "Congelados!",
            None,
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )

    assert error.value.status_code == 409
    assert error.value.code == "CATEGORY_SLUG_EXISTS"

import uuid

import pytest

from app.core.exceptions import ApiError
from app.models.category import Category
from app.models.product import Product
from app.services.products import ProductService


def seed_category(db_session) -> Category:
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    db_session.add(category)
    db_session.commit()
    return category


def test_product_defaults_to_active(db_session) -> None:
    category = seed_category(db_session)

    product = Product(id=uuid.uuid4(), category_id=category.id, name="Camiseta")
    db_session.add(product)
    db_session.commit()

    assert product.status == "ativo"
    assert db_session.get(Product, product.id).name == "Camiseta"


def test_archive_keeps_product_record(db_session) -> None:
    category = seed_category(db_session)
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Calca")
    db_session.add(product)
    db_session.commit()

    product.status = "arquivado"
    db_session.commit()

    assert db_session.get(Product, product.id).status == "arquivado"


def test_service_rejects_unknown_category(db_session) -> None:
    with pytest.raises(ApiError) as error:
        ProductService(db_session).create(
            "Produto",
            None,
            uuid.uuid4(),
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )

    assert error.value.status_code == 404
    assert error.value.code == "CATEGORY_NOT_FOUND"

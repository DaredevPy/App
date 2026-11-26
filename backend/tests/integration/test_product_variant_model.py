import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ApiError
from app.models.category import Category
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.services.product_variants import ProductVariantService


def seed_product(db_session) -> Product:
    category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
    product = Product(id=uuid.uuid4(), category_id=category.id, name="Camiseta")
    db_session.add_all([category, product])
    db_session.commit()
    return product


def test_sku_is_unique(db_session) -> None:
    product = seed_product(db_session)
    db_session.add_all(
        [
            ProductVariant(
                id=uuid.uuid4(), product_id=product.id, sku="SKU-1", price_cents=1000
            ),
            ProductVariant(
                id=uuid.uuid4(), product_id=product.id, sku="SKU-1", price_cents=2000
            ),
        ]
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_variant_defaults_to_active(db_session) -> None:
    product = seed_product(db_session)
    variant = ProductVariant(
        id=uuid.uuid4(), product_id=product.id, sku="SKU-2", price_cents=1990
    )
    db_session.add(variant)
    db_session.commit()

    assert variant.is_active is True
    assert db_session.get(ProductVariant, variant.id).price_cents == 1990


def test_service_rejects_unknown_product(db_session) -> None:
    with pytest.raises(ApiError) as error:
        ProductVariantService(db_session).create(
            uuid.uuid4(),
            {"sku": "SKU-3", "price_cents": 100},
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )

    assert error.value.status_code == 404
    assert error.value.code == "PRODUCT_NOT_FOUND"

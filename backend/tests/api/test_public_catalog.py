import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.category import Category
from app.models.product import Product
from app.models.product_variant import ProductVariant

BASE_URL = "/api/v1/store"


@pytest.fixture
def catalog_data():
    Base.metadata.create_all(engine)
    category_id = uuid.uuid4()
    inactive_category_id = uuid.uuid4()
    visible_id = uuid.uuid4()
    no_variant_id = uuid.uuid4()
    archived_id = uuid.uuid4()
    inactive_variant_id = uuid.uuid4()
    with SessionLocal() as db:
        db.add_all(
            [
                Category(id=category_id, name="Roupas", slug="roupas"),
                Category(
                    id=inactive_category_id,
                    name="Inativa",
                    slug="inativa",
                    is_active=False,
                ),
                Product(id=visible_id, category_id=category_id, name="Camiseta Azul"),
                Product(id=no_variant_id, category_id=category_id, name="Sem Variacao"),
                Product(
                    id=archived_id,
                    category_id=category_id,
                    name="Arquivada",
                    status="arquivado",
                ),
                Product(id=inactive_variant_id, category_id=category_id, name="Antiga"),
                ProductVariant(
                    id=uuid.uuid4(),
                    product_id=visible_id,
                    sku="AZUL-P",
                    price_cents=1990,
                    size="P",
                ),
                ProductVariant(
                    id=uuid.uuid4(),
                    product_id=archived_id,
                    sku="ARQ",
                    price_cents=1000,
                ),
                ProductVariant(
                    id=uuid.uuid4(),
                    product_id=inactive_variant_id,
                    sku="ANT",
                    price_cents=500,
                    is_active=False,
                ),
            ]
        )
        db.commit()
    yield {
        "category_id": str(category_id),
        "visible_id": str(visible_id),
        "archived_id": str(archived_id),
        "no_variant_id": str(no_variant_id),
    }
    with SessionLocal() as db:
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def test_public_categories_hide_inactive(catalog_data) -> None:
    client = TestClient(create_app())

    response = client.get(f"{BASE_URL}/categories")

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["name"] for item in items] == ["Roupas"]


def test_products_list_hides_unavailable(catalog_data) -> None:
    client = TestClient(create_app())

    response = client.get(f"{BASE_URL}/products")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["page"] == 1
    assert [item["name"] for item in body["items"]] == ["Camiseta Azul"]
    assert body["items"][0]["variants"][0]["price_cents"] == 1990


def test_search_and_category_filters(catalog_data) -> None:
    client = TestClient(create_app())

    found = client.get(BASE_URL + "/products", params={"search": "AZUL"}).json()
    missing = client.get(BASE_URL + "/products", params={"search": "inexistente"}).json()
    by_category = client.get(
        BASE_URL + "/products", params={"category_id": catalog_data["category_id"]}
    ).json()
    other_category = client.get(
        BASE_URL + "/products", params={"category_id": str(uuid.uuid4())}
    ).json()

    assert found["total"] == 1
    assert missing["total"] == 0
    assert by_category["total"] == 1
    assert other_category["total"] == 0


def test_pagination_is_capped(catalog_data) -> None:
    client = TestClient(create_app())

    second_page = client.get(
        BASE_URL + "/products", params={"page": 2, "page_size": 1}
    ).json()
    rejected = client.get(BASE_URL + "/products", params={"page_size": 100})

    assert second_page["items"] == []
    assert second_page["total"] == 1
    assert rejected.status_code == 422


def test_product_detail(catalog_data) -> None:
    client = TestClient(create_app())

    response = client.get(f"{BASE_URL}/products/{catalog_data['visible_id']}")

    assert response.status_code == 200
    assert response.json()["name"] == "Camiseta Azul"
    assert len(response.json()["variants"]) == 1


def test_product_detail_returns_not_found_for_unavailable(catalog_data) -> None:
    client = TestClient(create_app())

    archived = client.get(f"{BASE_URL}/products/{catalog_data['archived_id']}")
    no_variant = client.get(f"{BASE_URL}/products/{catalog_data['no_variant_id']}")
    unknown = client.get(f"{BASE_URL}/products/{uuid.uuid4()}")

    assert archived.status_code == 404
    assert archived.json()["error"]["code"] == "PRODUCT_NOT_FOUND"
    assert no_variant.json()["error"]["code"] == "PRODUCT_UNAVAILABLE"
    assert unknown.status_code == 404

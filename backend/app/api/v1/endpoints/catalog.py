import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.catalog import (
    PublicCategoryListResponse,
    PublicCategoryResponse,
    PublicProductListResponse,
    PublicProductResponse,
    PublicVariantResponse,
)
from app.services.catalog import CatalogService

router = APIRouter(prefix="/store", tags=["storefront"])


def _public_product(product, variants) -> PublicProductResponse:
    return PublicProductResponse(
        id=product.id,
        category_id=product.category_id,
        name=product.name,
        description=product.description,
        variants=[PublicVariantResponse.model_validate(variant) for variant in variants],
    )


@router.get("/categories", response_model=PublicCategoryListResponse)
def list_public_categories(db: Session = Depends(get_db)) -> PublicCategoryListResponse:
    categories = CatalogService(db).list_categories()
    return PublicCategoryListResponse(
        items=[PublicCategoryResponse.model_validate(category) for category in categories]
    )


@router.get("/products", response_model=PublicProductListResponse)
def list_public_products(
    category_id: uuid.UUID | None = None,
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PublicProductListResponse:
    service = CatalogService(db)
    products, total = service.list_products(
        category_id=category_id, search=search, page=page, page_size=page_size
    )
    return PublicProductListResponse(
        items=[
            _public_product(product, service.list_variants(product.id))
            for product in products
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/products/{product_id}", response_model=PublicProductResponse)
def get_public_product(
    product_id: uuid.UUID, db: Session = Depends(get_db)
) -> PublicProductResponse:
    product, variants = CatalogService(db).get_product(product_id)
    return _public_product(product, variants)

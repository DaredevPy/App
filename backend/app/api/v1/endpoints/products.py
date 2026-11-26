import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.db.session import get_db
from app.schemas.product import (
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductStatus,
    ProductUpdate,
)
from app.services.products import ProductService

router = APIRouter(prefix="/admin/products", tags=["products"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.get("", response_model=ProductListResponse)
def list_products(
    category_id: uuid.UUID | None = None,
    status: ProductStatus | None = None,
    include_archived: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    products, total = ProductService(db).list_filtered(
        category_id=category_id,
        status=status,
        include_archived=include_archived,
        page=page,
        page_size=page_size,
        search=search,
    )
    return ProductListResponse(
        items=[ProductResponse.model_validate(product) for product in products],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: uuid.UUID,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductResponse:
    return ProductResponse.model_validate(ProductService(db).get(product_id))


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(
    payload: ProductCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductResponse:
    ip_address, user_agent = _client_info(request)
    product = ProductService(db).create(
        payload.name,
        payload.description,
        payload.category_id,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ProductResponse.model_validate(product)


@router.patch("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductResponse:
    ip_address, user_agent = _client_info(request)
    product = ProductService(db).update(
        product_id,
        payload.model_dump(exclude_unset=True),
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ProductResponse.model_validate(product)


@router.delete("/{product_id}", response_model=ProductResponse)
def archive_product(
    product_id: uuid.UUID,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> ProductResponse:
    ip_address, user_agent = _client_info(request)
    product = ProductService(db).archive(
        product_id,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ProductResponse.model_validate(product)

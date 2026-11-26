import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.db.session import get_db
from app.schemas.product_variant import (
    VariantCreate,
    VariantListResponse,
    VariantResponse,
    VariantUpdate,
)
from app.services.product_variants import ProductVariantService

router = APIRouter(tags=["product-variants"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.get("/admin/products/{product_id}/variants", response_model=VariantListResponse)
def list_variants(
    product_id: uuid.UUID,
    include_inactive: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=64),
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VariantListResponse:
    variants, total = ProductVariantService(db).list_filtered(
        product_id,
        include_inactive=include_inactive,
        page=page,
        page_size=page_size,
        search=search,
    )
    return VariantListResponse(
        items=[VariantResponse.model_validate(variant) for variant in variants],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/admin/products/{product_id}/variants",
    response_model=VariantResponse,
    status_code=201,
)
def create_variant(
    product_id: uuid.UUID,
    payload: VariantCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VariantResponse:
    ip_address, user_agent = _client_info(request)
    variant = ProductVariantService(db).create(
        product_id,
        payload.model_dump(),
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return VariantResponse.model_validate(variant)


@router.get("/admin/variants/{variant_id}", response_model=VariantResponse)
def get_variant(
    variant_id: uuid.UUID,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VariantResponse:
    return VariantResponse.model_validate(ProductVariantService(db).get(variant_id))


@router.patch("/admin/variants/{variant_id}", response_model=VariantResponse)
def update_variant(
    variant_id: uuid.UUID,
    payload: VariantUpdate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VariantResponse:
    ip_address, user_agent = _client_info(request)
    variant = ProductVariantService(db).update(
        variant_id,
        payload.model_dump(exclude_unset=True),
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return VariantResponse.model_validate(variant)


@router.delete("/admin/variants/{variant_id}", response_model=VariantResponse)
def deactivate_variant(
    variant_id: uuid.UUID,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> VariantResponse:
    ip_address, user_agent = _client_info(request)
    variant = ProductVariantService(db).deactivate(
        variant_id,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return VariantResponse.model_validate(variant)

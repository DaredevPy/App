import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.db.session import get_db
from app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)
from app.services.categories import CategoryService

router = APIRouter(prefix="/admin/categories", tags=["categories"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.get("", response_model=CategoryListResponse)
def list_categories(
    include_inactive: bool = False,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryListResponse:
    categories = CategoryService(db).list_all(include_inactive=include_inactive)
    return CategoryListResponse(
        items=[CategoryResponse.model_validate(category) for category in categories]
    )


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(
    category_id: uuid.UUID,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return CategoryResponse.model_validate(CategoryService(db).get(category_id))


@router.post("", response_model=CategoryResponse, status_code=201)
def create_category(
    payload: CategoryCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    ip_address, user_agent = _client_info(request)
    category = CategoryService(db).create(
        payload.name,
        payload.description,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return CategoryResponse.model_validate(category)


@router.patch("/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    ip_address, user_agent = _client_info(request)
    category = CategoryService(db).update(
        category_id,
        payload.model_dump(exclude_unset=True),
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return CategoryResponse.model_validate(category)


@router.delete("/{category_id}", response_model=CategoryResponse)
def deactivate_category(
    category_id: uuid.UUID,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    ip_address, user_agent = _client_info(request)
    category = CategoryService(db).deactivate(
        category_id,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return CategoryResponse.model_validate(category)

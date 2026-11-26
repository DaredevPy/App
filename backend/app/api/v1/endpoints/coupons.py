import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.db.session import get_db
from app.schemas.coupon import (
    CouponCreate,
    CouponListResponse,
    CouponResponse,
    CouponUpdate,
)
from app.services.coupon import CouponService

router = APIRouter(prefix="/admin/coupons", tags=["coupons"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.get("", response_model=CouponListResponse)
def list_coupons(
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CouponListResponse:
    coupons = CouponService(db).list_all()
    return CouponListResponse(
        items=[CouponResponse.model_validate(coupon) for coupon in coupons]
    )


@router.post("", response_model=CouponResponse, status_code=201)
def create_coupon(
    payload: CouponCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CouponResponse:
    ip_address, user_agent = _client_info(request)
    coupon = CouponService(db).create(
        payload,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return CouponResponse.model_validate(coupon)


@router.patch("/{coupon_id}", response_model=CouponResponse)
def update_coupon(
    coupon_id: uuid.UUID,
    payload: CouponUpdate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CouponResponse:
    ip_address, user_agent = _client_info(request)
    coupon = CouponService(db).update(
        coupon_id,
        payload,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return CouponResponse.model_validate(coupon)

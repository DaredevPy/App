import csv
import io
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.core.exceptions import ApiError
from app.db.session import get_db
from app.schemas.coupon import (
    CouponCreate,
    CouponListResponse,
    CouponResponse,
    CouponUpdate,
    CouponUsageResponse,
)
from app.services.coupon import CouponService

router = APIRouter(prefix="/admin/coupons", tags=["coupons"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.get("", response_model=CouponListResponse)
def list_coupons(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=40),
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CouponListResponse:
    coupons, total = CouponService(db).list_filtered(
        page=page, page_size=page_size, search=search
    )
    return CouponListResponse(
        items=[CouponResponse.model_validate(coupon) for coupon in coupons],
        total=total,
        page=page,
        page_size=page_size,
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


@router.get("/usage", response_model=CouponUsageResponse)
def usage_report(
    start_date: date | None = None,
    end_date: date | None = None,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> CouponUsageResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_RANGE",
            message="Intervalo de datas invalido.",
        )
    return CouponService(db).usage_report(start_date, end_date)


@router.get("/usage.csv")
def usage_report_csv(
    start_date: date | None = None,
    end_date: date | None = None,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Response:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_RANGE",
            message="Intervalo de datas invalido.",
        )
    report = CouponService(db).usage_report(start_date, end_date)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["codigo", "usos", "pedidos", "desconto_centavos"])
    for item in report.items:
        writer.writerow(
            [item.code, item.used_count, item.orders_count, item.total_discount_cents]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="cupons.csv"'},
    )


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

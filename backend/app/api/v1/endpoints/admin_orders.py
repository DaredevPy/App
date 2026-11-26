import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.core.exceptions import ApiError
from app.db.session import get_db
from app.schemas.order import OrderListResponse, OrderResponse
from app.services.order import OrderService

router = APIRouter(prefix="/admin/orders", tags=["orders"])


@router.get("", response_model=OrderListResponse)
def list_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    customer_email: str | None = Query(default=None, max_length=254),
    start_date: date | None = None,
    end_date: date | None = None,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_RANGE",
            message="Intervalo de datas invalido.",
        )
    service = OrderService(db)
    orders, total = service.orders.list_filtered(
        page=page,
        page_size=page_size,
        customer_email=customer_email,
        start_date=start_date,
        end_date=end_date,
    )
    return OrderListResponse(
        items=[service.to_response(order) for order in orders],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: uuid.UUID,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> OrderResponse:
    service = OrderService(db)
    return service.to_response(service.get(order_id))

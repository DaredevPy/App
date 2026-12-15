import uuid

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.order import CheckoutInput, CheckoutResponse, PublicOrderResponse
from app.services.order import OrderService

router = APIRouter(prefix="/store", tags=["storefront"])


@router.post("/checkout", response_model=CheckoutResponse, status_code=201)
def checkout(
    payload: CheckoutInput,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> CheckoutResponse:
    return OrderService(db).checkout(payload, idempotency_key=idempotency_key)


@router.get("/orders/{order_id}", response_model=PublicOrderResponse)
def get_visitor_order(
    order_id: uuid.UUID,
    x_order_token: str = Header(alias="X-Order-Token"),
    db: Session = Depends(get_db),
) -> PublicOrderResponse:
    service = OrderService(db)
    order = service.get_for_visitor(order_id, x_order_token)
    return service.to_public_response(order)

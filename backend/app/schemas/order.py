import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.cart import CartItemInput


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_name: str
    variant_sku: str
    color: str | None
    size: str | None
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_name: str
    customer_email: str
    status: str
    payment_method: str
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    coupon_code: str | None
    reservation_expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse] = Field(default_factory=list)


class PublicOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_name: str
    variant_sku: str
    color: str | None
    size: str | None
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class PublicOrderResponse(BaseModel):
    """Consulta p?blica: exp?e estado e ?ltima atualiza??o, sem dados internos."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    coupon_code: str | None
    reservation_expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    items: list[PublicOrderItemResponse] = Field(default_factory=list)


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    page_size: int


class CheckoutInput(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: str = Field(max_length=254)
    items: list[CartItemInput] = Field(min_length=1, max_length=50)
    coupon_code: str | None = Field(default=None, max_length=40)
    payment_method: str = Field(default="pix", max_length=20)


class CheckoutResponse(BaseModel):
    order: OrderResponse
    access_token: str


class OrderStatusTransitionInput(BaseModel):
    status: str = Field(min_length=1, max_length=40)
    note: str | None = Field(default=None, max_length=500)


class OrderStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: str | None
    to_status: str
    actor_type: str
    actor_email: str | None
    note: str | None
    created_at: datetime


class OrderStatusHistoryListResponse(BaseModel):
    items: list[OrderStatusHistoryResponse]

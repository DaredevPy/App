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
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    coupon_code: str | None
    created_at: datetime
    items: list[OrderItemResponse] = Field(default_factory=list)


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


class CheckoutResponse(BaseModel):
    order: OrderResponse
    access_token: str

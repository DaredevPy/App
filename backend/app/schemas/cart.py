import uuid

from pydantic import BaseModel, Field

MAX_CODE_LENGTH = 40


class CartItemInput(BaseModel):
    variant_id: uuid.UUID
    quantity: int = Field(ge=1, le=99)


class CartValidationInput(BaseModel):
    items: list[CartItemInput] = Field(min_length=1, max_length=50)
    coupon_code: str | None = Field(default=None, max_length=MAX_CODE_LENGTH)


class ValidatedCartItemResponse(BaseModel):
    variant_id: uuid.UUID
    sku: str
    product_name: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class CartValidationResponse(BaseModel):
    items: list[ValidatedCartItemResponse]
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    coupon_code: str | None

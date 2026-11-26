import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CouponCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    description: str | None = Field(default=None, max_length=500)
    discount_type: Literal["percentual", "valor_fixo"]
    percent_basis_points: int | None = Field(default=None, ge=0, le=10000)
    discount_cents: int | None = Field(default=None, ge=0)
    min_subtotal_cents: int = Field(default=0, ge=0)
    max_discount_cents: int | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    expires_at: datetime | None = None
    is_active: bool = True


class CouponUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    expires_at: datetime | None = None
    max_discount_cents: int | None = Field(default=None, ge=0)


class CouponResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    description: str | None
    discount_type: str
    percent_basis_points: int | None
    discount_cents: int | None
    min_subtotal_cents: int
    max_discount_cents: int | None
    usage_limit: int | None
    used_count: int
    expires_at: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CouponListResponse(BaseModel):
    items: list[CouponResponse]
    total: int = 0
    page: int = 1
    page_size: int = 20


class CouponUsageItem(BaseModel):
    code: str
    used_count: int
    orders_count: int
    total_discount_cents: int


class CouponUsageResponse(BaseModel):
    items: list[CouponUsageItem]
    total_orders: int
    total_discount_cents: int

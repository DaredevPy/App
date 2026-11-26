import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    color: str | None = Field(default=None, max_length=80)
    size: str | None = Field(default=None, max_length=40)
    price_cents: int = Field(ge=0)
    weight_grams: int | None = Field(default=None, ge=0)
    width_mm: int | None = Field(default=None, ge=0)
    height_mm: int | None = Field(default=None, ge=0)
    depth_mm: int | None = Field(default=None, ge=0)


class VariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    color: str | None = Field(default=None, max_length=80)
    size: str | None = Field(default=None, max_length=40)
    price_cents: int | None = Field(default=None, ge=0)
    weight_grams: int | None = Field(default=None, ge=0)
    width_mm: int | None = Field(default=None, ge=0)
    height_mm: int | None = Field(default=None, ge=0)
    depth_mm: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def at_least_one_field(self) -> "VariantUpdate":
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo para atualizar.")
        return self


class VariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    sku: str
    color: str | None
    size: str | None
    price_cents: int
    weight_grams: int | None
    width_mm: int | None
    height_mm: int | None
    depth_mm: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VariantListResponse(BaseModel):
    items: list[VariantResponse]
    total: int = 0
    page: int = 1
    page_size: int = 20

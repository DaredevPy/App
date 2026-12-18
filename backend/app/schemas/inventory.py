import uuid
from datetime import datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InventoryCreate(BaseModel):
    variant_id: uuid.UUID
    quantity: int = Field(ge=0)
    low_stock_threshold: int = Field(default=0, ge=0)


class InventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    variant_id: uuid.UUID
    quantity: int
    reserved_quantity: int = 0
    available_quantity: int = 0
    low_stock_threshold: int
    created_at: datetime
    updated_at: datetime


class InventoryListResponse(BaseModel):
    items: list[InventoryResponse]


class MovementCreate(BaseModel):
    movement_type: Literal["entrada", "saida", "perda"]
    quantity: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=500)


class MovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    inventory_id: uuid.UUID
    movement_type: str
    quantity: int
    notes: str | None
    created_at: datetime


class MovementListResponse(BaseModel):
    items: list[MovementResponse]


class LowStockItemResponse(BaseModel):
    inventory_id: uuid.UUID
    variant_id: uuid.UUID
    sku: str
    product_name: str
    quantity: int
    low_stock_threshold: int


class LowStockResponse(BaseModel):
    items: list[LowStockItemResponse]
    total: int

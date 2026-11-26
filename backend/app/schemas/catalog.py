import uuid

from pydantic import BaseModel, ConfigDict


class PublicCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str


class PublicVariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    color: str | None
    size: str | None
    price_cents: int


class PublicProductResponse(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    name: str
    description: str | None
    variants: list[PublicVariantResponse]


class PublicCategoryListResponse(BaseModel):
    items: list[PublicCategoryResponse]


class PublicProductListResponse(BaseModel):
    items: list[PublicProductResponse]
    total: int
    page: int
    page_size: int

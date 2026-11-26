import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.product_variant import ProductVariant
from app.repositories.audit import AuditRepository
from app.repositories.products import ProductRepository
from app.repositories.product_variants import ProductVariantRepository

EDITABLE_FIELDS = {
    "sku",
    "color",
    "size",
    "price_cents",
    "weight_grams",
    "width_mm",
    "height_mm",
    "depth_mm",
}


class ProductVariantService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.variants = ProductVariantRepository(db)
        self.products = ProductRepository(db)

    def list_by_product(
        self, product_id: uuid.UUID, *, include_inactive: bool = False
    ) -> list[ProductVariant]:
        self._ensure_product(product_id)
        return self.variants.list_by_product(
            product_id, include_inactive=include_inactive
        )

    def list_filtered(
        self,
        product_id: uuid.UUID,
        *,
        include_inactive: bool,
        page: int,
        page_size: int,
        search: str | None = None,
    ) -> tuple[list[ProductVariant], int]:
        self._ensure_product(product_id)
        return self.variants.list_filtered(
            product_id,
            include_inactive=include_inactive,
            page=page,
            page_size=page_size,
            search=search,
        )

    def get(self, variant_id: uuid.UUID) -> ProductVariant:
        variant = self.variants.get_by_id(variant_id)
        if variant is None:
            raise ApiError(
                status_code=404,
                code="VARIANT_NOT_FOUND",
                message="Variacao nao encontrada.",
            )
        return variant

    def create(
        self,
        product_id: uuid.UUID,
        values: dict,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> ProductVariant:
        self._ensure_product(product_id)
        sku = self._normalize_sku(values["sku"])
        self._ensure_sku_available(sku)
        variant = self.variants.add(
            ProductVariant(
                id=uuid.uuid4(),
                product_id=product_id,
                sku=sku,
                color=self._clean_text(values.get("color")),
                size=self._clean_text(values.get("size")),
                price_cents=self._price(values["price_cents"]),
                weight_grams=values.get("weight_grams"),
                width_mm=values.get("width_mm"),
                height_mm=values.get("height_mm"),
                depth_mm=values.get("depth_mm"),
                is_active=True,
            )
        )
        self._record(
            "VARIANT_CREATED",
            variant,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"product_id": str(product_id)},
        )
        return variant

    def update(
        self,
        variant_id: uuid.UUID,
        changes: dict,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> ProductVariant:
        variant = self.get(variant_id)
        for field, value in changes.items():
            if field not in EDITABLE_FIELDS:
                raise ApiError(
                    status_code=422,
                    code="INVALID_VARIANT_FIELD",
                    message="Campo de variacao invalido.",
                )

        if "sku" in changes:
            sku = self._normalize_sku(changes["sku"])
            self._ensure_sku_available(sku, variant_id=variant.id)
            variant.sku = sku
        if "color" in changes:
            variant.color = self._clean_text(changes["color"])
        if "size" in changes:
            variant.size = self._clean_text(changes["size"])
        if "price_cents" in changes:
            variant.price_cents = self._price(changes["price_cents"])
        for field in ("weight_grams", "width_mm", "height_mm", "depth_mm"):
            if field in changes:
                setattr(variant, field, changes[field])

        self._record(
            "VARIANT_UPDATED",
            variant,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={"fields": sorted(changes)},
        )
        return variant

    def deactivate(
        self,
        variant_id: uuid.UUID,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> ProductVariant:
        variant = self.get(variant_id)
        variant.is_active = False
        self._record(
            "VARIANT_DEACTIVATED",
            variant,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            details={},
        )
        return variant

    def _ensure_product(self, product_id: uuid.UUID) -> None:
        if self.products.get_by_id(product_id) is None:
            raise ApiError(
                status_code=404,
                code="PRODUCT_NOT_FOUND",
                message="Produto nao encontrado.",
            )

    def _ensure_sku_available(
        self, sku: str, *, variant_id: uuid.UUID | None = None
    ) -> None:
        existing = self.variants.get_by_sku(sku)
        if existing is not None and existing.id != variant_id:
            raise ApiError(
                status_code=409,
                code="SKU_EXISTS",
                message="Ja existe variacao com este SKU.",
            )

    @staticmethod
    def _normalize_sku(value: object) -> str:
        sku = str(value).strip().upper()
        if not sku:
            raise ApiError(
                status_code=422,
                code="INVALID_SKU",
                message="SKU invalido.",
            )
        return sku

    @staticmethod
    def _price(value: object) -> int:
        price = int(value)
        if price < 0:
            raise ApiError(
                status_code=422,
                code="INVALID_PRICE",
                message="Preco nao pode ser negativo.",
            )
        return price

    @staticmethod
    def _clean_text(value: object) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    def _record(
        self,
        event_type: str,
        variant: ProductVariant,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None,
        user_agent: str | None,
        *,
        details: dict,
    ) -> None:
        AuditRepository(self.db).record(
            event_type,
            actor_id=actor_id,
            actor_email=actor_email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"variant_id": str(variant.id), **details},
        )
        self.db.commit()

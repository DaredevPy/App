from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.repositories.inventory import InventoryRepository
from app.schemas.cart import (
    CartValidationInput,
    CartValidationResponse,
    ValidatedCartItemResponse,
)
from app.services.coupon import CouponService


class CartService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.inventory = InventoryRepository(db)

    def validate(self, payload: CartValidationInput) -> CartValidationResponse:
        quantities: dict[UUID, int] = defaultdict(int)
        for item in payload.items:
            quantities[item.variant_id] += item.quantity

        statement = (
            select(ProductVariant, Product)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(ProductVariant.id.in_(list(quantities)))
        )
        rows = list(self.db.execute(statement))
        found = {variant.id: (variant, product) for variant, product in rows}

        errors: list[dict[str, object]] = []
        validated: list[ValidatedCartItemResponse] = []
        subtotal_cents = 0

        for variant_id, quantity in quantities.items():
            pair = found.get(variant_id)
            if pair is None:
                errors.append({"variant_id": str(variant_id), "code": "VARIANT_NOT_FOUND"})
                continue
            variant, product = pair
            if (
                not variant.is_active
                or product.status != "ativo"
                or variant.price_cents <= 0
            ):
                errors.append({"variant_id": str(variant_id), "code": "VARIANT_UNAVAILABLE"})
                continue

            stock = self.inventory.get_by_variant(variant_id)
            if stock is None or stock.quantity < quantity:
                errors.append({"variant_id": str(variant_id), "code": "INSUFFICIENT_STOCK"})
                continue

            line_total_cents = variant.price_cents * quantity
            subtotal_cents += line_total_cents
            validated.append(
                ValidatedCartItemResponse(
                    variant_id=variant_id,
                    sku=variant.sku,
                    product_name=product.name,
                    unit_price_cents=variant.price_cents,
                    quantity=quantity,
                    line_total_cents=line_total_cents,
                )
            )

        if errors:
            raise ApiError(
                status_code=409,
                code="CART_UNAVAILABLE",
                message="Carrinho contem itens indisponiveis.",
                details={"items": errors},
            )

        discount_cents, coupon = CouponService(self.db).apply(
            payload.coupon_code, subtotal_cents
        )
        return CartValidationResponse(
            items=validated,
            subtotal_cents=subtotal_cents,
            discount_cents=discount_cents,
            total_cents=subtotal_cents - discount_cents,
            coupon_code=coupon.code if coupon is not None else None,
        )

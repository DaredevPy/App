import hmac
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.core.security import generate_session_token, hash_token
from app.models.order import Order
from app.models.order_item import OrderItem
from app.repositories.audit import AuditRepository
from app.repositories.coupon import CouponRepository
from app.repositories.order import OrderRepository
from app.repositories.product_variants import ProductVariantRepository
from app.schemas.cart import CartValidationInput
from app.schemas.order import (
    CheckoutInput,
    CheckoutResponse,
    OrderItemResponse,
    OrderResponse,
)
from app.services.cart import CartService
from app.services.inventory import InventoryService


class OrderService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.variants = ProductVariantRepository(db)
        self.inventory = InventoryService(db)
        self.coupons = CouponRepository(db)

    def checkout(self, payload: CheckoutInput) -> CheckoutResponse:
        if "@" not in payload.customer_email or "." not in payload.customer_email:
            raise ApiError(
                status_code=422,
                code="INVALID_EMAIL",
                message="E-mail do cliente invalido.",
            )

        validation = CartService(self.db).validate(
            CartValidationInput(
                items=payload.items, coupon_code=payload.coupon_code
            )
        )
        access_token = generate_session_token()
        try:
            order = self.orders.add(
                Order(
                    id=uuid.uuid4(),
                    customer_name=payload.customer_name.strip(),
                    customer_email=payload.customer_email.strip().lower(),
                    subtotal_cents=validation.subtotal_cents,
                    discount_cents=validation.discount_cents,
                    total_cents=validation.total_cents,
                    coupon_code=validation.coupon_code,
                    access_token_hash=hash_token(access_token),
                )
            )

            for item in validation.items:
                variant_id = item.variant_id
                variant = self.variants.get_by_id(variant_id)
                if variant is None:
                    raise ApiError(
                        status_code=409,
                        code="VARIANT_UNAVAILABLE",
                        message="Variacao indisponivel na confirmacao.",
                    )
                self.inventory.debit(variant_id, item.quantity, commit=False)
                self.orders.add_item(
                    OrderItem(
                        id=uuid.uuid4(),
                        order_id=order.id,
                        product_id=variant.product_id,
                        variant_id=variant.id,
                        product_name=item.product_name,
                        variant_sku=variant.sku,
                        color=variant.color,
                        size=variant.size,
                        unit_price_cents=item.unit_price_cents,
                        quantity=item.quantity,
                        line_total_cents=item.line_total_cents,
                    )
                )

            if validation.coupon_code is not None:
                coupon = self.coupons.get_by_code(validation.coupon_code)
                if coupon is not None:
                    coupon.used_count += 1

            AuditRepository(self.db).record(
                "ORDER_CREATED",
                actor_id=None,
                actor_email=order.customer_email,
                ip_address=None,
                user_agent=None,
                details={
                    "order_id": str(order.id),
                    "total_cents": order.total_cents,
                    "coupon_code": order.coupon_code,
                },
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return CheckoutResponse(
            order=self.to_response(order), access_token=access_token
        )

    def get(self, order_id: uuid.UUID) -> Order:
        order = self.orders.get_by_id(order_id)
        if order is None:
            raise ApiError(
                status_code=404,
                code="ORDER_NOT_FOUND",
                message="Pedido nao encontrado.",
            )
        return order

    def get_for_visitor(self, order_id: uuid.UUID, token: str) -> Order:
        order = self.get(order_id)
        if not hmac.compare_digest(hash_token(token), order.access_token_hash):
            raise ApiError(
                status_code=404,
                code="ORDER_NOT_FOUND",
                message="Pedido nao encontrado.",
            )
        return order

    def get_by_access_token(self, token: str) -> Order:
        order = self.orders.get_by_token_hash(hash_token(token))
        if order is None:
            raise ApiError(
                status_code=404,
                code="ORDER_NOT_FOUND",
                message="Pedido nao encontrado.",
            )
        return order

    def to_response(self, order: Order) -> OrderResponse:
        return OrderResponse(
            id=order.id,
            customer_name=order.customer_name,
            customer_email=order.customer_email,
            subtotal_cents=order.subtotal_cents,
            discount_cents=order.discount_cents,
            total_cents=order.total_cents,
            coupon_code=order.coupon_code,
            created_at=order.created_at,
            items=[
                OrderItemResponse.model_validate(item)
                for item in self.orders.list_items(order.id)
            ],
        )

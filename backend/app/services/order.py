import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
import threading

_history_lock = threading.Lock()
_history_last_ts: datetime | None = None

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.core.security import generate_session_token, hash_token
from app.models.order import (
    Order,
    PAYMENT_METHOD_BOLETO,
    PAYMENT_METHODS,
)
from app.models.order_item import OrderItem
from app.models.order_status_history import (
    ALLOWED_ORDER_TRANSITIONS,
    ORDER_STATUS_AGUARDANDO_PAGAMENTO,
    ORDER_STATUS_CANCELADO,
    ORDER_STATUS_EXPIRADO,
    ORDER_STATUS_PAGAMENTO_CONFIRMADO,
    ORDER_STATUSES,
    OrderStatusHistory,
)
from app.repositories.audit import AuditRepository
from app.repositories.coupon import CouponRepository
from app.repositories.order import OrderRepository
from app.repositories.order_status_history import OrderStatusHistoryRepository
from app.repositories.product_variants import ProductVariantRepository
from app.schemas.cart import CartValidationInput
from app.schemas.order import (
    CheckoutInput,
    CheckoutResponse,
    OrderItemResponse,
    OrderResponse,
    OrderStatusHistoryResponse,
    PublicOrderItemResponse,
    PublicOrderResponse,
)
from app.services.cart import CartService
from app.services.stock_reservation import StockReservationService

IDEMPOTENCY_RETENTION = timedelta(days=7)


def _canonical_payload(payload: CheckoutInput) -> dict[str, object]:
    """Representacao canonica usada para detectar reuso da mesma chave."""
    coupon_code = (
        payload.coupon_code.strip().upper()
        if payload.coupon_code is not None
        else None
    )
    items = sorted(
        (
            {"variant_id": str(item.variant_id), "quantity": item.quantity}
            for item in payload.items
        ),
        key=lambda item: item["variant_id"],
    )
    payment_method = (payload.payment_method or "pix").strip().lower()
    return {
        "customer_name": payload.customer_name.strip(),
        "customer_email": payload.customer_email.strip().lower(),
        "coupon_code": coupon_code,
        "payment_method": payment_method,
        "items": items,
    }


def _payload_hash(payload: CheckoutInput) -> str:
    serialized = json.dumps(
        _canonical_payload(payload),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _next_history_timestamp() -> datetime:
    global _history_last_ts
    now = datetime.now(timezone.utc)
    with _history_lock:
        if _history_last_ts is not None and now <= _history_last_ts:
            now = _history_last_ts + timedelta(microseconds=1)
        _history_last_ts = now
    return now


class OrderService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.history = OrderStatusHistoryRepository(db)
        self.variants = ProductVariantRepository(db)
        self.coupons = CouponRepository(db)

    def checkout(
        self, payload: CheckoutInput, *, idempotency_key: str | None = None
    ) -> CheckoutResponse:
        key = self._normalize_idempotency_key(idempotency_key)
        payload_hash = _payload_hash(payload) if key is not None else None

        if key is not None:
            existing = self._find_by_idempotency_key(key)
            if existing is not None:
                replayed = self._replay_existing(existing, payload_hash)
                if replayed is not None:
                    return replayed

        if "@" not in payload.customer_email or "." not in payload.customer_email:
            raise ApiError(
                status_code=422,
                code="INVALID_EMAIL",
                message="E-mail do cliente invalido.",
            )
        payment_method = (payload.payment_method or "pix").strip().lower()
        if payment_method not in PAYMENT_METHODS:
            raise ApiError(
                status_code=422,
                code="INVALID_PAYMENT_METHOD",
                message="Metodo de pagamento invalido.",
            )

        validation = CartService(self.db).validate(
            CartValidationInput(
                items=payload.items, coupon_code=payload.coupon_code
            )
        )
        access_token = generate_session_token()
        reservation_service = StockReservationService(self.db)
        try:
            order = self.orders.add(
                Order(
                    id=uuid.uuid4(),
                    customer_name=payload.customer_name.strip(),
                    customer_email=payload.customer_email.strip().lower(),
                    status=ORDER_STATUS_AGUARDANDO_PAGAMENTO,
                    subtotal_cents=validation.subtotal_cents,
                    discount_cents=validation.discount_cents,
                    total_cents=validation.total_cents,
                    coupon_code=validation.coupon_code,
                    payment_method=payment_method,
                    idempotency_key=key,
                    idempotency_payload_hash=payload_hash,
                    access_token_hash=hash_token(access_token),
                )
            )
            self.history.add(
                OrderStatusHistory(
                    id=uuid.uuid4(),
                    order_id=order.id,
                    from_status=None,
                    to_status=ORDER_STATUS_AGUARDANDO_PAGAMENTO,
                    actor_type="system",
                    actor_id=None,
                    actor_email=None,
                    note=None,
                    created_at=_next_history_timestamp(),
                )
            )

            # Ordem deterministica por variant_id para evitar deadlock em travas.
            for item in sorted(validation.items, key=lambda value: str(value.variant_id)):
                variant_id = item.variant_id
                variant = self.variants.get_by_id(variant_id)
                if variant is None:
                    raise ApiError(
                        status_code=409,
                        code="VARIANT_UNAVAILABLE",
                        message="Variacao indisponivel na confirmacao.",
                    )
                order_item = OrderItem(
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
                self.orders.add_item(order_item)
                # Boleto: sem reserva e sem debito fisico. Pix/cartao: reserva 15 min.
                if payment_method != PAYMENT_METHOD_BOLETO:
                    reservation_service.reserve_for_order(
                        order_id=order.id,
                        order_item_id=order_item.id,
                        variant_id=variant.id,
                        quantity=item.quantity,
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
                    "status": order.status,
                    "payment_method": payment_method,
                },
            )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            if key is not None:
                existing = self._find_by_idempotency_key(key)
                if existing is not None:
                    replayed = self._replay_existing(existing, payload_hash)
                    if replayed is not None:
                        return replayed
            raise
        except Exception:
            self.db.rollback()
            raise

        return CheckoutResponse(
            order=self.to_response(order), access_token=access_token
        )

    def _normalize_idempotency_key(self, raw_key: str | None) -> str | None:
        if raw_key is None:
            return None
        value = raw_key.strip()
        if not value:
            raise ApiError(
                status_code=422,
                code="INVALID_IDEMPOTENCY_KEY",
                message="Cabecalho Idempotency-Key vazio ou invalido.",
            )
        try:
            return str(uuid.UUID(value))
        except ValueError:
            raise ApiError(
                status_code=422,
                code="INVALID_IDEMPOTENCY_KEY",
                message="Cabecalho Idempotency-Key deve ser um UUID.",
            ) from None

    def _find_by_idempotency_key(self, key: str) -> Order | None:
        return self.db.scalar(select(Order).where(Order.idempotency_key == key))

    def _replay_existing(
        self, existing: Order, payload_hash: str | None
    ) -> CheckoutResponse | None:
        if self._is_key_expired(existing):
            self._clear_idempotency(existing)
            return None
        self._ensure_same_payload(existing, payload_hash)
        return self._replay(existing)

    def _is_key_expired(self, order: Order) -> bool:
        if order.created_at is None:
            return False
        expires_at = _as_utc(order.created_at) + IDEMPOTENCY_RETENTION
        return datetime.now(timezone.utc) >= expires_at

    def _clear_idempotency(self, order: Order) -> None:
        # Mantem updated_at intacto: a limpeza nao altera outros campos do pedido.
        self.db.execute(
            update(Order)
            .where(Order.id == order.id)
            .values(
                idempotency_key=None,
                idempotency_payload_hash=None,
                updated_at=Order.updated_at,
            )
            .execution_options(synchronize_session=False)
        )

    def _ensure_same_payload(
        self, existing: Order, payload_hash: str | None
    ) -> None:
        stored_hash = existing.idempotency_payload_hash
        if stored_hash is None or payload_hash is None:
            # Pedido criado antes do hash: replay por compatibilidade.
            return
        if not hmac.compare_digest(stored_hash, payload_hash):
            raise ApiError(
                status_code=409,
                code="IDEMPOTENCY_KEY_REUSED",
                message=(
                    "Esta chave de idempotencia ja foi usada em uma compra "
                    "diferente. Use uma nova chave ou repita a compra original."
                ),
            )

    def purge_expired_idempotency_keys(self) -> int:
        cutoff = datetime.now(timezone.utc) - IDEMPOTENCY_RETENTION
        result = self.db.execute(
            update(Order)
            .where(
                Order.idempotency_key.is_not(None),
                Order.created_at < cutoff,
            )
            .values(
                idempotency_key=None,
                idempotency_payload_hash=None,
                updated_at=Order.updated_at,
            )
            .execution_options(synchronize_session=False)
        )
        self.db.commit()
        return result.rowcount or 0

    def _replay(self, order: Order) -> CheckoutResponse:
        access_token = generate_session_token()
        try:
            order.access_token_hash = hash_token(access_token)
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

    def transition_status(
        self,
        order_id: uuid.UUID,
        new_status: str,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        note: str | None = None,
    ) -> Order:
        target = new_status.strip().lower()
        if target not in ORDER_STATUSES:
            raise ApiError(
                status_code=422,
                code="INVALID_ORDER_STATUS",
                message="Estado de pedido invalido.",
            )

        order = self.get(order_id)
        current = order.status
        allowed = ALLOWED_ORDER_TRANSITIONS.get(current, set())
        if target not in allowed:
            raise ApiError(
                status_code=409,
                code="INVALID_STATUS_TRANSITION",
                message=(
                    f"Transicao de estado invalida: de '{current}' para '{target}'."
                ),
                details={"from_status": current, "to_status": target},
            )

        clean_note = note.strip() if note is not None else None
        if clean_note == "":
            clean_note = None
        reservation_service = StockReservationService(self.db)
        try:
            # D-05: confirmar pagamento converte reserva e debita fisico uma unica vez.
            # Conversao mista (parte ativa + parte expirada/sem reserva) e tudo-ou-nada
            # na mesma transacao: se faltar saldo, nada muda.
            if target == ORDER_STATUS_PAGAMENTO_CONFIRMADO:
                items = self.orders.list_items(order.id)
                reservation_service.confirm_for_order(
                    order_id=order.id,
                    items=[(item.variant_id, item.quantity) for item in items],
                )

            # D-05: cancelamento/expiracao do pedido libera reservas ativas.
            # Reserva convertida nunca e liberada/devolvida nesta missao.
            if target in {ORDER_STATUS_CANCELADO, ORDER_STATUS_EXPIRADO}:
                reservation_service.release_for_order(order.id)

            order.status = target
            self.history.add(
                OrderStatusHistory(
                    id=uuid.uuid4(),
                    order_id=order.id,
                    from_status=current,
                    to_status=target,
                    actor_type="admin",
                    actor_id=actor_id,
                    actor_email=actor_email,
                    note=clean_note,
                    created_at=_next_history_timestamp(),
                )
            )
            AuditRepository(self.db).record(
                "ORDER_STATUS_CHANGED",
                actor_id=actor_id,
                actor_email=actor_email,
                ip_address=None,
                user_agent=None,
                details={
                    "order_id": str(order.id),
                    "from_status": current,
                    "to_status": target,
                },
            )
            self.db.commit()
            self.db.refresh(order)
        except Exception:
            self.db.rollback()
            raise
        return order

    def list_status_history(self, order_id: uuid.UUID) -> list[OrderStatusHistory]:
        self.get(order_id)
        return self.history.list_by_order(order_id)

    def _reservation_summary(self, order_id: uuid.UUID) -> dict | None:
        return StockReservationService(self.db).get_order_reservation_summary(order_id)

    def to_response(self, order: Order) -> OrderResponse:
        summary = self._reservation_summary(order.id)
        return OrderResponse(
            id=order.id,
            customer_name=order.customer_name,
            customer_email=order.customer_email,
            status=order.status,
            payment_method=order.payment_method,
            subtotal_cents=order.subtotal_cents,
            discount_cents=order.discount_cents,
            total_cents=order.total_cents,
            coupon_code=order.coupon_code,
            reservation_expires_at=None if summary is None else summary["expires_at"],
            created_at=order.created_at,
            updated_at=order.updated_at,
            items=[
                OrderItemResponse.model_validate(item)
                for item in self.orders.list_items(order.id)
            ],
        )

    def to_public_response(self, order: Order) -> PublicOrderResponse:
        summary = self._reservation_summary(order.id)
        return PublicOrderResponse(
            id=order.id,
            status=order.status,
            subtotal_cents=order.subtotal_cents,
            discount_cents=order.discount_cents,
            total_cents=order.total_cents,
            coupon_code=order.coupon_code,
            reservation_expires_at=None if summary is None else summary["expires_at"],
            created_at=order.created_at,
            updated_at=order.updated_at,
            items=[
                PublicOrderItemResponse.model_validate(item)
                for item in self.orders.list_items(order.id)
            ],
        )

    def to_history_response(
        self, entry: OrderStatusHistory
    ) -> OrderStatusHistoryResponse:
        return OrderStatusHistoryResponse.model_validate(entry)







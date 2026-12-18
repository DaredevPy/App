import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.stock_reservation import (
    RESERVATION_STATUS_ATIVA,
    RESERVATION_STATUS_CONVERTIDA,
    RESERVATION_STATUS_EXPIRADA,
    RESERVATION_STATUS_LIBERADA,
    StockReservation,
)

RESERVATION_TTL = timedelta(minutes=15)
RESERVATION_EXTENSION = timedelta(minutes=15)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class StockReservationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def expire_due_for_variant(self, variant_id: uuid.UUID, *, now: datetime | None = None) -> int:
        now = now or _utcnow()
        result = self.db.execute(
            update(StockReservation)
            .where(
                StockReservation.variant_id == variant_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at <= now,
            )
            .values(status=RESERVATION_STATUS_EXPIRADA, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount or 0)

    def expire_due_for_order(self, order_id: uuid.UUID, *, now: datetime | None = None) -> int:
        now = now or _utcnow()
        result = self.db.execute(
            update(StockReservation)
            .where(
                StockReservation.order_id == order_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at <= now,
            )
            .values(status=RESERVATION_STATUS_EXPIRADA, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount or 0)

    def active_reserved_quantity(self, variant_id: uuid.UUID, *, now: datetime | None = None) -> int:
        now = now or _utcnow()
        self.expire_due_for_variant(variant_id, now=now)
        total = self.db.scalar(
            select(func.coalesce(func.sum(StockReservation.quantity), 0)).where(
                StockReservation.variant_id == variant_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at > now,
            )
        )
        return int(total or 0)

    def available_quantity(self, variant_id: uuid.UUID, *, now: datetime | None = None) -> int:
        now = now or _utcnow()
        inventory = self.db.scalar(
            select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
        )
        if inventory is None:
            return 0
        reserved = self.active_reserved_quantity(variant_id, now=now)
        available = int(inventory.quantity) - reserved
        return available if available > 0 else 0

    def reserve_for_order(
        self,
        *,
        order_id: uuid.UUID,
        order_item_id: uuid.UUID,
        variant_id: uuid.UUID,
        quantity: int,
        now: datetime | None = None,
    ) -> StockReservation:
        now = now or _utcnow()
        # Lock inventory row and expire due reservations for this variant in same tx.
        inventory = self.db.scalar(
            select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
        )
        if inventory is None:
            raise ApiError(
                status_code=409,
                code="INSUFFICIENT_STOCK",
                message="Estoque insuficiente para a quantidade solicitada.",
            )
        self.expire_due_for_variant(variant_id, now=now)
        reserved = self.db.scalar(
            select(func.coalesce(func.sum(StockReservation.quantity), 0)).where(
                StockReservation.variant_id == variant_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at > now,
            )
        )
        available = int(inventory.quantity) - int(reserved or 0)
        if available < quantity:
            raise ApiError(
                status_code=409,
                code="INSUFFICIENT_STOCK",
                message="Estoque insuficiente para a quantidade solicitada.",
            )
        reservation = StockReservation(
            id=uuid.uuid4(),
            order_id=order_id,
            order_item_id=order_item_id,
            variant_id=variant_id,
            quantity=quantity,
            status=RESERVATION_STATUS_ATIVA,
            expires_at=now + RESERVATION_TTL,
        )
        self.db.add(reservation)
        self.db.flush()
        return reservation

    def confirm_for_order(
        self,
        *,
        order_id: uuid.UUID,
        items: list[tuple[uuid.UUID, int]],
        now: datetime | None = None,
    ) -> int:
        """Converte reservas ativas e/ou debita parte expirada de forma atomica.

        - Agrega linhas duplicadas da mesma variante.
        - Trava inventario em ordem deterministica (variant_id).
        - Pre-valida tudo antes de mutar: se faltar saldo, nao muda nada.
        - Converte reservas ativas (gera movimentacao por reserva) e debita o
          restante expirado/sem reserva do disponivel, descontando reservas ativas.
        """
        now = now or _utcnow()
        needed: dict[uuid.UUID, int] = {}
        for variant_id, quantity in items:
            needed[variant_id] = needed.get(variant_id, 0) + int(quantity)

        variant_ids = sorted(needed.keys(), key=lambda value: str(value))
        plans: list[tuple[Inventory, list[StockReservation], int]] = []

        for variant_id in variant_ids:
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
            )
            if inventory is None:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )

            # Expira reservas vencidas desta variante (inclui as do pedido).
            self.expire_due_for_variant(variant_id, now=now)

            own_active = list(
                self.db.scalars(
                    select(StockReservation)
                    .where(
                        StockReservation.order_id == order_id,
                        StockReservation.variant_id == variant_id,
                        StockReservation.status == RESERVATION_STATUS_ATIVA,
                        StockReservation.expires_at > now,
                    )
                    .with_for_update()
                )
            )
            own_active_qty = sum(int(r.quantity) for r in own_active)

            total_active_variant = int(
                self.db.scalar(
                    select(func.coalesce(func.sum(StockReservation.quantity), 0)).where(
                        StockReservation.variant_id == variant_id,
                        StockReservation.status == RESERVATION_STATUS_ATIVA,
                        StockReservation.expires_at > now,
                    )
                )
                or 0
            )
            other_active_qty = total_active_variant - own_active_qty
            total_needed = needed[variant_id]
            missing_qty = total_needed - own_active_qty
            if missing_qty < 0:
                missing_qty = 0

            # Parte expirada/sem reserva so pode consumir disponivel que desconta
            # as reservas ativas (inclusive as proprias ativas do pedido).
            available_for_missing = int(inventory.quantity) - other_active_qty - own_active_qty
            if missing_qty > available_for_missing:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            if own_active_qty > int(inventory.quantity):
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )

            plans.append((inventory, own_active, missing_qty))

        movements_created = 0
        for inventory, own_active, missing_qty in plans:
            # Converte reservas ativas uma a uma (uma movimentacao por reserva/item).
            for reservation in own_active:
                updated = self.db.execute(
                    update(Inventory)
                    .where(
                        Inventory.id == inventory.id,
                        Inventory.quantity >= reservation.quantity,
                    )
                    .values(quantity=Inventory.quantity - reservation.quantity)
                )
                if updated.rowcount != 1:
                    raise ApiError(
                        status_code=409,
                        code="INSUFFICIENT_STOCK",
                        message="Estoque insuficiente para confirmar o pagamento.",
                    )
                self.db.add(
                    InventoryMovement(
                        id=uuid.uuid4(),
                        inventory_id=inventory.id,
                        movement_type="saida",
                        quantity=reservation.quantity,
                        notes=f"confirmacao_pagamento order={order_id}",
                    )
                )
                reservation.status = RESERVATION_STATUS_CONVERTIDA
                reservation.updated_at = now
                movements_created += 1

            # Debita parte expirada/sem reserva (agregada por variante).
            if missing_qty > 0:
                updated = self.db.execute(
                    update(Inventory)
                    .where(
                        Inventory.id == inventory.id,
                        Inventory.quantity >= missing_qty,
                    )
                    .values(quantity=Inventory.quantity - missing_qty)
                )
                if updated.rowcount != 1:
                    raise ApiError(
                        status_code=409,
                        code="INSUFFICIENT_STOCK",
                        message="Estoque insuficiente para confirmar o pagamento.",
                    )
                self.db.add(
                    InventoryMovement(
                        id=uuid.uuid4(),
                        inventory_id=inventory.id,
                        movement_type="saida",
                        quantity=missing_qty,
                        notes=f"confirmacao_pagamento_sem_reserva order={order_id}",
                    )
                )
                movements_created += 1

        return movements_created

    def convert_for_order(self, order_id: uuid.UUID, *, now: datetime | None = None) -> int:
        """Compat: converte apenas reservas ativas do pedido (sem tratar expiradas)."""
        now = now or _utcnow()
        self.expire_due_for_order(order_id, now=now)
        reservations = list(
            self.db.scalars(
                select(StockReservation)
                .where(
                    StockReservation.order_id == order_id,
                    StockReservation.status == RESERVATION_STATUS_ATIVA,
                    StockReservation.expires_at > now,
                )
                .with_for_update()
            )
        )
        converted = 0
        for reservation in reservations:
            inventory = self.db.scalar(
                select(Inventory)
                .where(Inventory.variant_id == reservation.variant_id)
                .with_for_update()
            )
            if inventory is None:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            updated = self.db.execute(
                update(Inventory)
                .where(
                    Inventory.id == inventory.id,
                    Inventory.quantity >= reservation.quantity,
                )
                .values(quantity=Inventory.quantity - reservation.quantity)
            )
            if updated.rowcount != 1:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            self.db.add(
                InventoryMovement(
                    id=uuid.uuid4(),
                    inventory_id=inventory.id,
                    movement_type="saida",
                    quantity=reservation.quantity,
                    notes=f"confirmacao_pagamento order={order_id}",
                )
            )
            reservation.status = RESERVATION_STATUS_CONVERTIDA
            reservation.updated_at = now
            converted += 1
        return converted

    def debit_items_without_reservation(
        self,
        *,
        order_id: uuid.UUID,
        items: list[tuple[uuid.UUID, int]],
        now: datetime | None = None,
    ) -> None:
        now = now or _utcnow()
        # agrega por variante para evitar debito parcial duplicado
        needed: dict[uuid.UUID, int] = {}
        for variant_id, quantity in items:
            needed[variant_id] = needed.get(variant_id, 0) + int(quantity)
        for variant_id in sorted(needed.keys(), key=lambda v: str(v)):
            quantity = needed[variant_id]
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
            )
            if inventory is None:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            self.expire_due_for_variant(variant_id, now=now)
            reserved = self.db.scalar(
                select(func.coalesce(func.sum(StockReservation.quantity), 0)).where(
                    StockReservation.variant_id == variant_id,
                    StockReservation.status == RESERVATION_STATUS_ATIVA,
                    StockReservation.expires_at > now,
                )
            )
            available = int(inventory.quantity) - int(reserved or 0)
            if available < quantity:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            updated = self.db.execute(
                update(Inventory)
                .where(Inventory.id == inventory.id, Inventory.quantity >= quantity)
                .values(quantity=Inventory.quantity - quantity)
            )
            if updated.rowcount != 1:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Estoque insuficiente para confirmar o pagamento.",
                )
            self.db.add(
                InventoryMovement(
                    id=uuid.uuid4(),
                    inventory_id=inventory.id,
                    movement_type="saida",
                    quantity=quantity,
                    notes=f"confirmacao_pagamento_sem_reserva order={order_id}",
                )
            )

    def release_for_order(self, order_id: uuid.UUID, *, now: datetime | None = None) -> int:
        now = now or _utcnow()
        self.expire_due_for_order(order_id, now=now)
        result = self.db.execute(
            update(StockReservation)
            .where(
                StockReservation.order_id == order_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at > now,
            )
            .values(status=RESERVATION_STATUS_LIBERADA, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount or 0)

    def mark_payment_started(self, order_id: uuid.UUID, *, now: datetime | None = None) -> int:
        """Registers payment-start signal on active non-expired reservations.
        Does not extend by itself; use extend_for_payment_started to extend once."""
        now = now or _utcnow()
        self.expire_due_for_order(order_id, now=now)
        result = self.db.execute(
            update(StockReservation)
            .where(
                StockReservation.order_id == order_id,
                StockReservation.status == RESERVATION_STATUS_ATIVA,
                StockReservation.expires_at > now,
                StockReservation.payment_started_at.is_(None),
            )
            .values(payment_started_at=now, updated_at=now)
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount or 0)

    def extend_for_payment_started(self, order_id: uuid.UUID, *, now: datetime | None = None) -> int:
        """Extend active reservations by 15 min once, only when payment was started.
        Refuses second extension or expired/converted/released reservations."""
        now = now or _utcnow()
        self.expire_due_for_order(order_id, now=now)
        reservations = list(
            self.db.scalars(
                select(StockReservation)
                .where(StockReservation.order_id == order_id)
                .with_for_update()
            )
        )
        if not reservations:
            raise ApiError(
                status_code=404,
                code="RESERVATION_NOT_FOUND",
                message="Reserva nao encontrada para o pedido.",
            )

        active = [
            r
            for r in reservations
            if r.status == RESERVATION_STATUS_ATIVA and _as_utc(r.expires_at) > now
        ]
        if not active:
            raise ApiError(
                status_code=409,
                code="RESERVATION_NOT_EXTENDABLE",
                message="Reserva nao pode ser prorrogada neste estado.",
            )

        not_started = [r for r in active if r.payment_started_at is None]
        if not_started:
            raise ApiError(
                status_code=409,
                code="PAYMENT_NOT_STARTED",
                message="Pagamento nao iniciado; prorrogacao recusada.",
            )

        already_extended = [r for r in active if r.extended_at is not None]
        if already_extended:
            raise ApiError(
                status_code=409,
                code="RESERVATION_ALREADY_EXTENDED",
                message="Reserva ja foi prorrogada uma vez.",
            )

        for reservation in active:
            reservation.expires_at = _as_utc(reservation.expires_at) + RESERVATION_EXTENSION
            reservation.extended_at = now
            reservation.updated_at = now
        self.db.flush()
        return len(active)

    def get_order_reservation_summary(self, order_id: uuid.UUID, *, now: datetime | None = None) -> dict | None:
        now = now or _utcnow()
        self.expire_due_for_order(order_id, now=now)
        rows = list(
            self.db.scalars(select(StockReservation).where(StockReservation.order_id == order_id))
        )
        if not rows:
            return None
        active = [r for r in rows if r.status == RESERVATION_STATUS_ATIVA and _as_utc(r.expires_at) > now]
        status = "none"
        expires_at = None
        if active:
            status = RESERVATION_STATUS_ATIVA
            expires_at = min(_as_utc(r.expires_at) for r in active)
        elif any(r.status == RESERVATION_STATUS_CONVERTIDA for r in rows):
            status = RESERVATION_STATUS_CONVERTIDA
        elif any(r.status == RESERVATION_STATUS_EXPIRADA for r in rows):
            status = RESERVATION_STATUS_EXPIRADA
        elif any(r.status == RESERVATION_STATUS_LIBERADA for r in rows):
            status = RESERVATION_STATUS_LIBERADA
        return {"status": status, "expires_at": expires_at}

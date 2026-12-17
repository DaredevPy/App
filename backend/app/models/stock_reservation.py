from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

RESERVATION_STATUS_ATIVA = "ativa"
RESERVATION_STATUS_CONVERTIDA = "convertida"
RESERVATION_STATUS_LIBERADA = "liberada"
RESERVATION_STATUS_EXPIRADA = "expirada"

RESERVATION_STATUSES = {
    RESERVATION_STATUS_ATIVA,
    RESERVATION_STATUS_CONVERTIDA,
    RESERVATION_STATUS_LIBERADA,
    RESERVATION_STATUS_EXPIRADA,
}


class StockReservation(Base):
    __tablename__ = "stock_reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_stock_reservations_quantity_positive"),
        CheckConstraint(
            "status in ('ativa','convertida','liberada','expirada')",
            name="ck_stock_reservations_status_valid",
        ),
        Index("ix_stock_reservations_order_id", "order_id"),
        Index("ix_stock_reservations_variant_status", "variant_id", "status"),
        Index("ix_stock_reservations_expires_at", "expires_at"),
        Index("ix_stock_reservations_order_item_id", "order_item_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE")
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_items.id", ondelete="CASCADE")
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("product_variants.id", ondelete="RESTRICT")
    )
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=RESERVATION_STATUS_ATIVA
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    extended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    payment_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

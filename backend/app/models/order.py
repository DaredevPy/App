import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PAYMENT_METHOD_PIX = "pix"
PAYMENT_METHOD_CARTAO = "cartao"
PAYMENT_METHOD_BOLETO = "boleto"
PAYMENT_METHODS = {PAYMENT_METHOD_PIX, PAYMENT_METHOD_CARTAO, PAYMENT_METHOD_BOLETO}


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("access_token_hash", name="uq_orders_access_token_hash"),
        Index("ix_orders_access_token_hash", "access_token_hash"),
        Index("ix_orders_status", "status"),
        Index("uq_orders_idempotency_key", "idempotency_key", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_email: Mapped[str] = mapped_column(String(254), index=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, server_default="aguardando_pagamento"
    )
    subtotal_cents: Mapped[int] = mapped_column(Integer)
    discount_cents: Mapped[int] = mapped_column(Integer)
    total_cents: Mapped[int] = mapped_column(Integer)
    coupon_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    payment_method: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PAYMENT_METHOD_PIX, server_default=PAYMENT_METHOD_PIX
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_payload_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    access_token_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

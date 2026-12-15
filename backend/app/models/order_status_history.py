from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Estados canonicos (D-11 / Missao 4). Valor persistido em snake_case.
ORDER_STATUS_AGUARDANDO_PAGAMENTO = "aguardando_pagamento"
ORDER_STATUS_PAGAMENTO_CONFIRMADO = "pagamento_confirmado"
ORDER_STATUS_AGUARDANDO_INICIO_PRODUCAO = "aguardando_inicio_producao"
ORDER_STATUS_EM_PRODUCAO = "em_producao"
ORDER_STATUS_AGUARDANDO_APROVACAO_CLIENTE = "aguardando_aprovacao_cliente"
ORDER_STATUS_PRODUCAO_CONCLUIDA = "producao_concluida"
ORDER_STATUS_PREPARANDO_ENVIO = "preparando_envio"
ORDER_STATUS_ENVIADO = "enviado"
ORDER_STATUS_ENTREGUE = "entregue"
ORDER_STATUS_CANCELADO = "cancelado"
ORDER_STATUS_EXPIRADO = "expirado"

ORDER_STATUSES = {
    ORDER_STATUS_AGUARDANDO_PAGAMENTO,
    ORDER_STATUS_PAGAMENTO_CONFIRMADO,
    ORDER_STATUS_AGUARDANDO_INICIO_PRODUCAO,
    ORDER_STATUS_EM_PRODUCAO,
    ORDER_STATUS_AGUARDANDO_APROVACAO_CLIENTE,
    ORDER_STATUS_PRODUCAO_CONCLUIDA,
    ORDER_STATUS_PREPARANDO_ENVIO,
    ORDER_STATUS_ENVIADO,
    ORDER_STATUS_ENTREGUE,
    ORDER_STATUS_CANCELADO,
    ORDER_STATUS_EXPIRADO,
}

TERMINAL_ORDER_STATUSES = {
    ORDER_STATUS_ENTREGUE,
    ORDER_STATUS_CANCELADO,
    ORDER_STATUS_EXPIRADO,
}

ALLOWED_ORDER_TRANSITIONS: dict[str, set[str]] = {
    ORDER_STATUS_AGUARDANDO_PAGAMENTO: {
        ORDER_STATUS_PAGAMENTO_CONFIRMADO,
        ORDER_STATUS_CANCELADO,
        ORDER_STATUS_EXPIRADO,
    },
    ORDER_STATUS_PAGAMENTO_CONFIRMADO: {
        ORDER_STATUS_AGUARDANDO_INICIO_PRODUCAO,
        ORDER_STATUS_PREPARANDO_ENVIO,
        ORDER_STATUS_CANCELADO,
    },
    ORDER_STATUS_AGUARDANDO_INICIO_PRODUCAO: {
        ORDER_STATUS_EM_PRODUCAO,
        ORDER_STATUS_CANCELADO,
    },
    ORDER_STATUS_EM_PRODUCAO: {
        ORDER_STATUS_AGUARDANDO_APROVACAO_CLIENTE,
        ORDER_STATUS_PRODUCAO_CONCLUIDA,
    },
    ORDER_STATUS_AGUARDANDO_APROVACAO_CLIENTE: {
        ORDER_STATUS_EM_PRODUCAO,
        ORDER_STATUS_PRODUCAO_CONCLUIDA,
    },
    ORDER_STATUS_PRODUCAO_CONCLUIDA: {ORDER_STATUS_PREPARANDO_ENVIO},
    ORDER_STATUS_PREPARANDO_ENVIO: {ORDER_STATUS_ENVIADO},
    ORDER_STATUS_ENVIADO: {ORDER_STATUS_ENTREGUE},
    ORDER_STATUS_ENTREGUE: set(),
    ORDER_STATUS_CANCELADO: set(),
    ORDER_STATUS_EXPIRADO: set(),
}


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"
    __table_args__ = (
        Index("ix_order_status_history_order_id", "order_id"),
        Index("ix_order_status_history_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE")
    )
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40))
    actor_type: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    actor_email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

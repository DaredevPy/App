import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order_status_history import OrderStatusHistory


class OrderStatusHistoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, entry: OrderStatusHistory) -> OrderStatusHistory:
        self.db.add(entry)
        self.db.flush()
        return entry

    def list_by_order(self, order_id: uuid.UUID) -> list[OrderStatusHistory]:
        statement = (
            select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id == order_id)
            .order_by(OrderStatusHistory.created_at, OrderStatusHistory.id)
        )
        return list(self.db.scalars(statement))

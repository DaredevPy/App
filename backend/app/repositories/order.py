import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.order_item import OrderItem

STORE_TIMEZONE = ZoneInfo("America/Sao_Paulo")
UTC = timezone.utc


class OrderRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Order]:
        return list(self.db.scalars(select(Order).order_by(Order.created_at.desc())))

    def list_filtered(
        self,
        *,
        page: int,
        page_size: int,
        customer_email: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[list[Order], int]:
        statement = select(Order)
        count_statement = select(func.count()).select_from(Order)
        conditions = []
        if customer_email:
            conditions.append(
                func.lower(Order.customer_email) == customer_email.strip().lower()
            )
        if start_date is not None:
            local_start = datetime.combine(start_date, time.min, tzinfo=STORE_TIMEZONE)
            conditions.append(Order.created_at >= local_start.astimezone(UTC))
        if end_date is not None:
            local_end = datetime.combine(
                end_date + timedelta(days=1), time.min, tzinfo=STORE_TIMEZONE
            )
            conditions.append(Order.created_at < local_end.astimezone(UTC))
        for condition in conditions:
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        total = self.db.scalar(count_statement) or 0
        orders = list(
            self.db.scalars(
                statement
                .order_by(Order.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return orders, total

    def get_by_id(self, order_id: uuid.UUID) -> Order | None:
        return self.db.get(Order, order_id)

    def get_by_token_hash(self, token_hash: str) -> Order | None:
        return self.db.scalar(select(Order).where(Order.access_token_hash == token_hash))

    def add(self, order: Order) -> Order:
        self.db.add(order)
        self.db.flush()
        return order

    def add_item(self, item: OrderItem) -> OrderItem:
        self.db.add(item)
        self.db.flush()
        return item

    def list_items(self, order_id: uuid.UUID) -> list[OrderItem]:
        statement = (
            select(OrderItem)
            .where(OrderItem.order_id == order_id)
            .order_by(OrderItem.created_at)
        )
        return list(self.db.scalars(statement))

from collections import defaultdict
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.repositories.order import STORE_TIMEZONE, OrderRepository
from app.schemas.report import SalesByDay, SalesReportResponse

UTC = timezone.utc


def _local_day(created_at: datetime) -> date:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return created_at.astimezone(STORE_TIMEZONE).date()


class ReportService:
    def __init__(self, db: Session) -> None:
        self.orders = OrderRepository(db)

    def sales_report(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> SalesReportResponse:
        orders = [
            order
            for order in self.orders.list_all()
            if (start_date is None or _local_day(order.created_at) >= start_date)
            and (end_date is None or _local_day(order.created_at) <= end_date)
        ]
        by_day: dict[object, dict[str, int]] = defaultdict(
            lambda: {"orders_count": 0, "revenue_cents": 0}
        )
        total_discount_cents = 0
        items_sold = 0
        total_revenue_cents = 0

        for order in orders:
            day = _local_day(order.created_at)
            by_day[day]["orders_count"] += 1
            by_day[day]["revenue_cents"] += order.total_cents
            total_revenue_cents += order.total_cents
            total_discount_cents += order.discount_cents
            items_sold += sum(item.quantity for item in self.orders.list_items(order.id))

        total_orders = len(orders)
        return SalesReportResponse(
            total_orders=total_orders,
            total_revenue_cents=total_revenue_cents,
            total_discount_cents=total_discount_cents,
            items_sold=items_sold,
            average_order_cents=(
                total_revenue_cents // total_orders if total_orders else 0
            ),
            by_day=[
                SalesByDay(
                    date=day,
                    orders_count=values["orders_count"],
                    revenue_cents=values["revenue_cents"],
                )
                for day, values in sorted(by_day.items(), reverse=True)
            ],
        )

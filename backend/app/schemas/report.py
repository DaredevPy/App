from datetime import date

from pydantic import BaseModel


class SalesByDay(BaseModel):
    date: date
    orders_count: int
    revenue_cents: int


class SalesReportResponse(BaseModel):
    total_orders: int
    total_revenue_cents: int
    total_discount_cents: int
    items_sold: int
    average_order_cents: int
    by_day: list[SalesByDay]

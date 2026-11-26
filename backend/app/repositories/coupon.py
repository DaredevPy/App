import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.coupon import Coupon


class CouponRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Coupon]:
        return list(self.db.scalars(select(Coupon).order_by(Coupon.created_at)))

    def list_filtered(
        self, *, page: int, page_size: int, search: str | None = None
    ) -> tuple[list[Coupon], int]:
        statement = select(Coupon)
        count_statement = select(func.count()).select_from(Coupon)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            condition = or_(
                Coupon.code.ilike(pattern),
                Coupon.description.ilike(pattern),
            )
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)
        total = self.db.scalar(count_statement) or 0
        coupons = list(
            self.db.scalars(
                statement
                .order_by(Coupon.created_at)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return coupons, total

    def get_by_id(self, coupon_id: uuid.UUID) -> Coupon | None:
        return self.db.get(Coupon, coupon_id)

    def get_by_code(self, code: str) -> Coupon | None:
        return self.db.scalar(select(Coupon).where(Coupon.code == code.upper()))

    def add(self, coupon: Coupon) -> Coupon:
        self.db.add(coupon)
        self.db.flush()
        return coupon

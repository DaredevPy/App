import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.coupon import Coupon


class CouponRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Coupon]:
        return list(self.db.scalars(select(Coupon).order_by(Coupon.created_at)))

    def get_by_id(self, coupon_id: uuid.UUID) -> Coupon | None:
        return self.db.get(Coupon, coupon_id)

    def get_by_code(self, code: str) -> Coupon | None:
        return self.db.scalar(select(Coupon).where(Coupon.code == code.upper()))

    def add(self, coupon: Coupon) -> Coupon:
        self.db.add(coupon)
        self.db.flush()
        return coupon

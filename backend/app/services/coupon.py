import uuid
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.coupon import Coupon
from app.repositories.audit import AuditRepository
from app.repositories.coupon import CouponRepository
from app.repositories.order import OrderRepository
from app.schemas.coupon import (
    CouponCreate,
    CouponUpdate,
    CouponUsageItem,
    CouponUsageResponse,
)


class CouponService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.coupons = CouponRepository(db)

    def list_all(self) -> list[Coupon]:
        return self.coupons.list_all()

    def list_filtered(
        self, *, page: int, page_size: int, search: str | None = None
    ) -> tuple[list[Coupon], int]:
        return self.coupons.list_filtered(
            page=page, page_size=page_size, search=search
        )

    def usage_report(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> CouponUsageResponse:
        grouped: dict[str, dict[str, int]] = {}
        for order in OrderRepository(self.db).list_all():
            if (start_date is not None and order.created_at.date() < start_date) or (
                end_date is not None and order.created_at.date() > end_date
            ):
                continue
            if order.coupon_code is None:
                continue
            entry = grouped.setdefault(
                order.coupon_code,
                {"orders_count": 0, "total_discount_cents": 0},
            )
            entry["orders_count"] += 1
            entry["total_discount_cents"] += order.discount_cents

        items = [
            CouponUsageItem(
                code=coupon.code,
                used_count=coupon.used_count,
                orders_count=grouped.get(coupon.code, {}).get("orders_count", 0),
                total_discount_cents=grouped.get(coupon.code, {}).get(
                    "total_discount_cents", 0
                ),
            )
            for coupon in self.coupons.list_all()
        ]
        return CouponUsageResponse(
            items=items,
            total_orders=sum(item.orders_count for item in items),
            total_discount_cents=sum(item.total_discount_cents for item in items),
        )

    def get(self, coupon_id: uuid.UUID) -> Coupon:
        coupon = self.coupons.get_by_id(coupon_id)
        if coupon is None:
            raise ApiError(
                status_code=404,
                code="COUPON_NOT_FOUND",
                message="Cupom nao encontrado.",
            )
        return coupon

    def create(
        self,
        payload: CouponCreate,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Coupon:
        code = payload.code.strip().upper()
        if self.coupons.get_by_code(code) is not None:
            raise ApiError(
                status_code=409,
                code="COUPON_EXISTS",
                message="Este codigo de cupom ja existe.",
            )
        if payload.discount_type == "percentual":
            if payload.percent_basis_points is None or payload.percent_basis_points <= 0:
                raise ApiError(
                    status_code=422,
                    code="INVALID_COUPON",
                    message="Cupom percentual exige percent_basis_points maior que zero.",
                )
        elif payload.discount_cents is None or payload.discount_cents <= 0:
            raise ApiError(
                status_code=422,
                code="INVALID_COUPON",
                message="Cupom de valor fixo exige discount_cents maior que zero.",
            )

        coupon = self.coupons.add(
            Coupon(
                id=uuid.uuid4(),
                code=code,
                description=payload.description,
                discount_type=payload.discount_type,
                percent_basis_points=payload.percent_basis_points
                if payload.discount_type == "percentual"
                else None,
                discount_cents=payload.discount_cents
                if payload.discount_type == "valor_fixo"
                else None,
                min_subtotal_cents=payload.min_subtotal_cents,
                max_discount_cents=payload.max_discount_cents,
                usage_limit=payload.usage_limit,
                used_count=0,
                expires_at=payload.expires_at,
                is_active=payload.is_active,
            )
        )
        self._audit(
            "COUPON_CREATED",
            coupon,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            {"coupon_id": str(coupon.id), "code": coupon.code},
        )
        self.db.commit()
        return coupon

    def update(
        self,
        coupon_id: uuid.UUID,
        payload: CouponUpdate,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Coupon:
        coupon = self.get(coupon_id)
        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(coupon, field, value)
        self._audit(
            "COUPON_UPDATED",
            coupon,
            actor_id,
            actor_email,
            ip_address,
            user_agent,
            {"coupon_id": str(coupon.id), "fields": sorted(changes)},
        )
        self.db.commit()
        return coupon

    def apply(self, code: str | None, subtotal_cents: int) -> tuple[int, Coupon | None]:
        if code is None:
            return 0, None
        normalized = code.strip().upper()
        coupon = self.coupons.get_by_code(normalized)
        if coupon is None:
            raise ApiError(
                status_code=404,
                code="COUPON_NOT_FOUND",
                message="Cupom nao encontrado.",
            )
        if not coupon.is_active:
            raise ApiError(
                status_code=409,
                code="COUPON_INACTIVE",
                message="Cupom inativo.",
            )
        if coupon.expires_at is not None:
            expires_at = coupon.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= datetime.now(timezone.utc):
                raise ApiError(
                    status_code=409,
                    code="COUPON_EXPIRED",
                    message="Cupom expirado.",
                )
        if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
            raise ApiError(
                status_code=409,
                code="COUPON_EXHAUSTED",
                message="Cupom sem usos disponiveis.",
            )
        if subtotal_cents < coupon.min_subtotal_cents:
            raise ApiError(
                status_code=409,
                code="COUPON_MIN_SUBTOTAL",
                message="Subtotal minimo nao atingido para este cupom.",
            )

        if coupon.discount_type == "percentual":
            basis_points = coupon.percent_basis_points or 0
            discount = (subtotal_cents * basis_points + 5000) // 10000
            if coupon.max_discount_cents is not None:
                discount = min(discount, coupon.max_discount_cents)
        else:
            discount = coupon.discount_cents or 0

        discount = min(discount, subtotal_cents)
        return discount, coupon

    def _audit(
        self,
        event_type: str,
        coupon: Coupon,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None,
        user_agent: str | None,
        details: dict[str, object],
    ) -> None:
        AuditRepository(self.db).record(
            event_type,
            actor_id=actor_id,
            actor_email=actor_email,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details,
        )

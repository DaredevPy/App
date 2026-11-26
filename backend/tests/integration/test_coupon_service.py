import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.exceptions import ApiError
from app.models.coupon import Coupon
from app.repositories.coupon import CouponRepository
from app.schemas.coupon import CouponCreate
from app.services.coupon import CouponService


def actor() -> dict[str, object]:
    return {
        "actor_id": uuid.uuid4(),
        "actor_email": "admin@example.com",
    }


def test_code_is_normalized_and_unique(db_session) -> None:
    service = CouponService(db_session)
    payload = CouponCreate(code="  bemvindo10 ", discount_type="valor_fixo", discount_cents=1000)

    created = service.create(payload, **actor())

    assert created.code == "BEMVINDO10"
    with pytest.raises(ApiError) as duplicate:
        service.create(payload, **actor())
    assert duplicate.value.code == "COUPON_EXISTS"


def test_percent_discount_uses_basis_points_and_cap(db_session) -> None:
    service = CouponService(db_session)
    coupon = service.create(
        CouponCreate(
            code="DEZ",
            discount_type="percentual",
            percent_basis_points=1500,
            max_discount_cents=200,
        ),
        **actor(),
    )

    discount, applied = service.apply("dez", 1990)

    assert applied is not None
    assert applied.id == coupon.id
    assert discount == 200


def test_fixed_discount_respects_minimum_and_subtotal(db_session) -> None:
    service = CouponService(db_session)
    service.create(
        CouponCreate(
            code="CINCO",
            discount_type="valor_fixo",
            discount_cents=500,
            min_subtotal_cents=1000,
        ),
        **actor(),
    )

    with pytest.raises(ApiError) as below_minimum:
        service.apply("CINCO", 300)
    assert below_minimum.value.code == "COUPON_MIN_SUBTOTAL"

    service.create(
        CouponCreate(
            code="MENOR",
            discount_type="valor_fixo",
            discount_cents=500,
        ),
        **actor(),
    )
    assert service.apply("MENOR", 300)[0] == 300


def test_coupon_rejects_invalid_states(db_session) -> None:
    service = CouponService(db_session)
    service.create(
        CouponCreate(
            code="EXPIRADO",
            discount_type="valor_fixo",
            discount_cents=500,
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
        ),
        **actor(),
    )
    service.create(
        CouponCreate(
            code="INATIVO",
            discount_type="valor_fixo",
            discount_cents=500,
            is_active=False,
        ),
        **actor(),
    )
    service.create(
        CouponCreate(
            code="ESGOTADO",
            discount_type="valor_fixo",
            discount_cents=500,
            usage_limit=1,
        ),
        **actor(),
    )
    esgotado = CouponRepository(db_session).get_by_code("ESGOTADO")
    esgotado.used_count = 1
    db_session.commit()

    expired = pytest.raises(ApiError, lambda: service.apply("EXPIRADO", 1000))
    inactive = pytest.raises(ApiError, lambda: service.apply("INATIVO", 1000))
    exhausted = pytest.raises(ApiError, lambda: service.apply("ESGOTADO", 1000))
    missing = pytest.raises(ApiError, lambda: service.apply("NAOEXISTE", 1000))

    assert expired.value.code == "COUPON_EXPIRED"
    assert inactive.value.code == "COUPON_INACTIVE"
    assert exhausted.value.code == "COUPON_EXHAUSTED"
    assert missing.value.code == "COUPON_NOT_FOUND"

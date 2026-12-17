import uuid
from datetime import datetime, timedelta, timezone

from app.models.order import Order
from app.services.order import OrderService


def _make_order(
    *,
    key: str | None,
    payload_hash: str | None,
    created_at: datetime,
    email: str,
) -> Order:
    return Order(
        id=uuid.uuid4(),
        customer_name="Cliente",
        customer_email=email,
        subtotal_cents=100,
        discount_cents=0,
        total_cents=100,
        coupon_code=None,
        idempotency_key=key,
        idempotency_payload_hash=payload_hash,
        access_token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        created_at=created_at,
        updated_at=created_at,
    )


def test_purge_expired_idempotency_keys_clears_only_expired(
    db_session,
) -> None:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    expired = _make_order(
        key=str(uuid.uuid4()),
        payload_hash="a" * 64,
        created_at=now - timedelta(days=8),
        email="expired@example.com",
    )
    expired_without_hash = _make_order(
        key=str(uuid.uuid4()),
        payload_hash=None,
        created_at=now - timedelta(days=7, seconds=1),
        email="expired2@example.com",
    )
    recent = _make_order(
        key=str(uuid.uuid4()),
        payload_hash="b" * 64,
        created_at=now - timedelta(days=1),
        email="recent@example.com",
    )
    no_key = _make_order(
        key=None,
        payload_hash=None,
        created_at=now - timedelta(days=8),
        email="nokey@example.com",
    )
    db_session.add_all([expired, expired_without_hash, recent, no_key])
    db_session.commit()

    expired_id = expired.id
    expired_without_hash_id = expired_without_hash.id
    recent_id = recent.id
    no_key_id = no_key.id
    recent_key = recent.idempotency_key

    cleared = OrderService(db_session).purge_expired_idempotency_keys()

    assert cleared == 2
    db_session.expire_all()

    expired_after = db_session.get(Order, expired_id)
    assert expired_after.idempotency_key is None
    assert expired_after.idempotency_payload_hash is None
    assert expired_after.updated_at.astimezone(timezone.utc) == now - timedelta(days=8)

    expired_without_hash_after = db_session.get(Order, expired_without_hash_id)
    assert expired_without_hash_after.idempotency_key is None
    assert expired_without_hash_after.idempotency_payload_hash is None

    recent_after = db_session.get(Order, recent_id)
    assert recent_after.idempotency_key == recent_key
    assert recent_after.idempotency_payload_hash == "b" * 64

    no_key_after = db_session.get(Order, no_key_id)
    assert no_key_after.idempotency_key is None

    assert db_session.query(Order).count() == 4

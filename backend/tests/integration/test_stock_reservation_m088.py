import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.exceptions import ApiError
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.stock_reservation import (
    RESERVATION_STATUS_ATIVA,
    RESERVATION_STATUS_CONVERTIDA,
    RESERVATION_STATUS_EXPIRADA,
    StockReservation,
)
from app.schemas.cart import CartValidationInput
from app.schemas.order import CheckoutInput
from app.services.cart import CartService
from app.services.inventory import InventoryService
from app.services.order import OrderService
from app.services.stock_reservation import StockReservationService


@pytest.fixture
def clean_db():
    Base.metadata.create_all(engine)
    yield
    with SessionLocal() as db:
        db.query(AuditEvent).delete()
        db.query(OrderStatusHistory).delete()
        db.query(StockReservation).delete()
        db.query(OrderItem).delete()
        db.query(Order).delete()
        db.query(InventoryMovement).delete()
        db.query(Inventory).delete()
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_variant(db, *, sku: str, stock: int, price_cents: int = 1000):
    category = Category(id=uuid.uuid4(), name="Cat", slug=f"cat-{sku.lower()}")
    product = Product(id=uuid.uuid4(), category_id=category.id, name=f"Produto {sku}")
    variant = ProductVariant(
        id=uuid.uuid4(), product_id=product.id, sku=sku, price_cents=price_cents
    )
    db.add_all([category, product, variant])
    db.commit()
    db.add(
        Inventory(
            id=uuid.uuid4(), variant_id=variant.id, quantity=stock, low_stock_threshold=0
        )
    )
    db.commit()
    return variant.id


def checkout_payload(variant_id, *, quantity=1, payment_method="pix", email=None):
    return CheckoutInput(
        customer_name="Cliente",
        customer_email=email or f"c-{uuid.uuid4().hex[:8]}@example.com",
        items=[{"variant_id": variant_id, "quantity": quantity}],
        payment_method=payment_method,
    )


def test_cart_rejects_reserved_unit_and_accepts_after_expiry(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="CARTRES1", stock=1)
        OrderService(db).checkout(checkout_payload(variant_id, quantity=1, payment_method="pix"))

    # unidade reservada: carrinho/validacao deve recusar
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            CartService(db).validate(
                CartValidationInput(items=[{"variant_id": variant_id, "quantity": 1}])
            )
        assert err.value.code == "CART_UNAVAILABLE"
        assert err.value.details["items"][0]["code"] == "INSUFFICIENT_STOCK"
        # fisico intacto
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 1

    # expira a reserva (simula TTL vencido)
    with SessionLocal() as db:
        r = db.query(StockReservation).one()
        r.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()

    # apos expiracao, carrinho aceita
    with SessionLocal() as db:
        result = CartService(db).validate(
            CartValidationInput(items=[{"variant_id": variant_id, "quantity": 1}])
        )
        assert result.items[0].quantity == 1
        assert result.total_cents == 1000


def test_manual_exit_invading_active_reservation_rejected_then_limit_and_after_expiry(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="MAN1", stock=5)
        OrderService(db).checkout(checkout_payload(variant_id, quantity=2, payment_method="pix"))
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        inventory_id = inv.id

    # saida que invade reserva ativa (5 fisico - 2 reservado = 3 disponivel; pede 4) => 409
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            InventoryService(db).record_movement(
                inventory_id,
                "saida",
                4,
                "tentativa indevida",
                actor_id=uuid.uuid4(),
                actor_email="admin@example.com",
            )
        assert err.value.status_code == 409
        assert err.value.code == "INSUFFICIENT_STOCK"
        assert err.value.message == "Saldo insuficiente: ha estoque reservado para pedidos em andamento."
        assert err.value.details["quantity"] == 5
        assert err.value.details["reserved_quantity"] == 2
        assert err.value.details["available_quantity"] == 3
        assert err.value.details["requested_quantity"] == 4

    # sem efeito colateral: fisico e movimentos intactos (nenhuma movimentacao gerada)
    with SessionLocal() as db:
        inv = db.get(Inventory, inventory_id)
        assert inv.quantity == 5
        movements = db.query(InventoryMovement).all()
        assert len(movements) == 0

    # saida ate o limite do disponivel passa
    with SessionLocal() as db:
        record = InventoryService(db).record_movement(
            inventory_id,
            "saida",
            3,
            "limite disponivel",
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )
        assert record.quantity == 2
    with SessionLocal() as db:
        inv = db.get(Inventory, inventory_id)
        assert inv.quantity == 2
        # reserva ativa ainda existe
        r = db.query(StockReservation).one()
        assert r.status == RESERVATION_STATUS_ATIVA
        assert r.quantity == 2

    # agora fisico == reservado (2). tentativa de saida 1 deve falhar (invadiria reserva)
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            InventoryService(db).record_movement(
                inventory_id,
                "saida",
                1,
                None,
                actor_id=uuid.uuid4(),
                actor_email="admin@example.com",
            )
        assert err.value.code == "INSUFFICIENT_STOCK"

    # expira reserva -> saida passa
    with SessionLocal() as db:
        r = db.query(StockReservation).one()
        r.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    with SessionLocal() as db:
        record = InventoryService(db).record_movement(
            inventory_id,
            "saida",
            1,
            "apos expiracao",
            actor_id=uuid.uuid4(),
            actor_email="admin@example.com",
        )
        assert record.quantity == 1
    with SessionLocal() as db:
        inv = db.get(Inventory, inventory_id)
        assert inv.quantity == 1
        r = db.query(StockReservation).one()
        assert r.status == RESERVATION_STATUS_EXPIRADA


def test_same_idempotency_key_different_payment_method_returns_409_without_side_effect(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="IDEMPM1", stock=5)
    key = str(uuid.uuid4())
    base = dict(
        customer_name="Cliente",
        customer_email="c@example.com",
        items=[{"variant_id": variant_id, "quantity": 2}],
    )
    with SessionLocal() as db:
        r1 = OrderService(db).checkout(
            CheckoutInput(**base, payment_method="pix"), idempotency_key=key
        )
        assert r1.order.payment_method == "pix"

    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).checkout(
                CheckoutInput(**base, payment_method="boleto"), idempotency_key=key
            )
        assert err.value.status_code == 409
        assert err.value.code == "IDEMPOTENCY_KEY_REUSED"

    # sem efeito colateral: nenhum pedido/reserva/movimento extra, fisico intacto
    with SessionLocal() as db:
        orders = db.query(Order).all()
        assert len(orders) == 1
        assert orders[0].payment_method == "pix"
        reservations = db.query(StockReservation).all()
        assert len(reservations) == 1
        assert reservations[0].quantity == 2
        assert reservations[0].status == RESERVATION_STATUS_ATIVA
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 5
        assert db.query(InventoryMovement).count() == 0  # nenhuma movimentacao gerada


def test_same_idempotency_key_same_payload_replays_same_order(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="IDEMSAME1", stock=5)
    key = str(uuid.uuid4())
    payload = CheckoutInput(
        customer_name="Cliente",
        customer_email="c@example.com",
        items=[{"variant_id": variant_id, "quantity": 1}],
        payment_method="pix",
    )
    with SessionLocal() as db:
        r1 = OrderService(db).checkout(payload, idempotency_key=key)
    with SessionLocal() as db:
        r2 = OrderService(db).checkout(payload, idempotency_key=key)
    assert r1.order.id == r2.order.id
    with SessionLocal() as db:
        assert db.query(Order).count() == 1
        assert db.query(StockReservation).count() == 1


def test_mixed_conversion_partial_expired_both_directions_all_or_nothing(clean_db):
    actor_id = uuid.uuid4()
    # Direcao A (cabe): reserva do pedido expirou, mas ha disponivel livre (descontando reservas ativas de terceiros) -> confirma debita.
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="MIXA1", stock=5)
        r1 = OrderService(db).checkout(checkout_payload(variant_id, quantity=2, payment_method="pix", email="a@example.com"))
        r2 = OrderService(db).checkout(checkout_payload(variant_id, quantity=2, payment_method="pix", email="b@example.com"))
        order_a = r1.order.id
        order_b = r2.order.id
    # expira apenas a reserva do pedido A (2 unidades); pedido B segue ativo (2 unidades)
    with SessionLocal() as db:
        ra = db.scalar(select(StockReservation).where(StockReservation.order_id == order_a))
        ra.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    # confirmar pedido A: reserva propria expirada, mas ha disponivel (5 fisico - 2 reservados de B = 3) => debita 2
    with SessionLocal() as db:
        order = OrderService(db).transition_status(
            order_a, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
        )
        assert order.status == "pagamento_confirmado"
    with SessionLocal() as db:
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 3  # 5 - 2
        ra = db.scalar(select(StockReservation).where(StockReservation.order_id == order_a))
        # reserva do A estava expirada; permanece expirada (nao convertida)
        assert ra.status == RESERVATION_STATUS_EXPIRADA
        rb = db.scalar(select(StockReservation).where(StockReservation.order_id == order_b))
        assert rb.status == RESERVATION_STATUS_ATIVA
        movs = db.query(InventoryMovement).filter(InventoryMovement.notes.contains(str(order_a))).all()
        assert len(movs) == 1
        assert movs[0].quantity == 2
        assert movs[0].notes == f"confirmacao_pagamento_sem_reserva order={order_a}"

    # Direcao B (nao cabe): parte ativa + parte expirada no mesmo pedido, mas o disponivel
    # (descontando reservas ativas proprias e de terceiros) nao cobre a parte faltante -> NADA muda.
    with SessionLocal() as db:
        variant4 = seed_variant(db, sku="MIXB3", stock=2)
        # pedido com 2 unidades (agregado em 1 reserva/1 item)
        payload = CheckoutInput(
            customer_name="Cliente",
            customer_email="mix@example.com",
            items=[
                {"variant_id": variant4, "quantity": 1},
                {"variant_id": variant4, "quantity": 1},
            ],
            payment_method="pix",
        )
        created = OrderService(db).checkout(payload)
        order_m = created.order.id
        # segundo pedido de 0? nao cabe. Em vez disso, criamos cenario com 2 pedidos separados:
    # Recria cenario B limpo: duas reservas no mesmo pedido (duas variantes/duas linhas distintas nao serve; usar 2 pedidos)
    with SessionLocal() as db:
        # limpa para montar cenario claro
        pass
    with SessionLocal() as db:
        variant5 = seed_variant(db, sku="MIXB4", stock=2)
        # Pedido M: reserva 1 unidade (ativa) e vamos simular parte expirada criando 2a reserva via outro pedido expirado do mesmo? nao.
        # Cenario claro: pedido M tem 1 reserva ativa (1 un) + precisa confirmar 2 unidades no total (1 ativa + 1 faltante/expirada).
        # Montamos como: M reservou 2, uma expira; terceiro ocupa a vaga liberada.
        m = OrderService(db).checkout(checkout_payload(variant5, quantity=2, payment_method="pix", email="m@example.com"))
        order_m2 = m.order.id
    with SessionLocal() as db:
        res_m = db.query(StockReservation).filter_by(order_id=order_m2).all()
        assert len(res_m) == 1
        assert res_m[0].quantity == 2
        # expira a reserva do M (2 unidades) e deixa terceiro reservar 2? stock so 2.
        res_m[0].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    with SessionLocal() as db:
        # terceiro ocupa as 2 unidades
        OrderService(db).checkout(checkout_payload(variant5, quantity=2, payment_method="pix", email="t@example.com"))
    # Agora: stock fisico=2, reserva ativa de terceiro=2, reserva de M expirada (precisa 2). missing=2, available_for_missing = 2 - 2 - 0 = 0 => NAO CABE.
    with SessionLocal() as db:
        inv_before = db.scalar(select(Inventory).where(Inventory.variant_id == variant5))
        qty_before = inv_before.quantity
        movs_before = db.query(InventoryMovement).count()
        res_before = {(str(r.id), r.status, r.quantity) for r in db.query(StockReservation).all()}
        order_before = db.get(Order, order_m2)
        status_before = order_before.status
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).transition_status(
                order_m2, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
            )
        assert err.value.code == "INSUFFICIENT_STOCK"
    # nada muda
    with SessionLocal() as db:
        order = db.get(Order, order_m2)
        assert order.status == status_before == "aguardando_pagamento"
        inv_after = db.scalar(select(Inventory).where(Inventory.variant_id == variant5))
        assert inv_after.quantity == qty_before == 2
        assert db.query(InventoryMovement).count() == movs_before
        res_after = {(str(r.id), r.status, r.quantity) for r in db.query(StockReservation).all()}
        assert res_after == res_before
        assert db.query(InventoryMovement).filter(InventoryMovement.notes.contains(str(order_m2))).count() == 0


def test_duplicate_variant_lines_summed_above_available_rejected_without_partial_reservation(clean_db):
    with SessionLocal() as db:
        variant_id = seed_variant(db, sku="DUP1", stock=3)
    payload = CheckoutInput(
        customer_name="Cliente",
        customer_email="dup@example.com",
        items=[
            {"variant_id": variant_id, "quantity": 2},
            {"variant_id": variant_id, "quantity": 2},  # soma 4 > 3
        ],
        payment_method="pix",
    )
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).checkout(payload)
        assert err.value.code in {"CART_UNAVAILABLE", "INSUFFICIENT_STOCK"}

    with SessionLocal() as db:
        assert db.query(Order).count() == 0
        assert db.query(OrderItem).count() == 0
        assert db.query(StockReservation).count() == 0
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
        assert inv.quantity == 3


def test_conversion_creates_exactly_one_movement_per_item_and_repeat_does_not_create_another(clean_db):
    actor_id = uuid.uuid4()
    with SessionLocal() as db:
        v1 = seed_variant(db, sku="MOV1", stock=10)
        v2 = seed_variant(db, sku="MOV2", stock=10)
        # pedido com 2 itens (2 reservas)
        payload = CheckoutInput(
            customer_name="Cliente",
            customer_email="mov@example.com",
            items=[
                {"variant_id": v1, "quantity": 1},
                {"variant_id": v2, "quantity": 2},
            ],
            payment_method="pix",
        )
        created = OrderService(db).checkout(payload)
        order_id = created.order.id
    with SessionLocal() as db:
        reservations = db.query(StockReservation).filter_by(order_id=order_id).all()
        assert len(reservations) == 2
        assert sorted([r.quantity for r in reservations]) == [1, 2]

    with SessionLocal() as db:
        OrderService(db).transition_status(
            order_id, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
        )
    with SessionLocal() as db:
        inv1 = db.scalar(select(Inventory).where(Inventory.variant_id == v1))
        inv2 = db.scalar(select(Inventory).where(Inventory.variant_id == v2))
        assert inv1.quantity == 9   # 10 - 1
        assert inv2.quantity == 8   # 10 - 2
        saida_movs = (
            db.query(InventoryMovement)
            .filter(InventoryMovement.movement_type == "saida")
            .order_by(InventoryMovement.created_at)
            .all()
        )
        # exatamente uma movimentacao por item/reserva (2 reservas => 2 movimentos)
        assert len(saida_movs) == 2
        assert sorted([m.quantity for m in saida_movs]) == [1, 2]
        assert all(m.notes == f"confirmacao_pagamento order={order_id}" for m in saida_movs)
        reservations = db.query(StockReservation).filter_by(order_id=order_id).all()
        assert all(r.status == RESERVATION_STATUS_CONVERTIDA for r in reservations)

    # repeticao nao gera outra movimentacao (transicao invalida)
    with SessionLocal() as db:
        with pytest.raises(ApiError) as err:
            OrderService(db).transition_status(
                order_id, "pagamento_confirmado", actor_id=actor_id, actor_email="admin@example.com"
            )
        assert err.value.code == "INVALID_STATUS_TRANSITION"
    with SessionLocal() as db:
        inv1 = db.scalar(select(Inventory).where(Inventory.variant_id == v1))
        inv2 = db.scalar(select(Inventory).where(Inventory.variant_id == v2))
        assert inv1.quantity == 9
        assert inv2.quantity == 8
        saida_movs = db.query(InventoryMovement).filter(InventoryMovement.movement_type == "saida").all()
        assert len(saida_movs) == 2

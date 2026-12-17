import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.coupon import Coupon
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.login_attempt import LoginAttempt
from app.models.order import Order
from app.models.stock_reservation import StockReservation
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1"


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
        db.query(Coupon).delete()
        db.query(ProductVariant).delete()
        db.query(Product).delete()
        db.query(Category).delete()
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed(clean_db) -> str:
    variant_id = uuid.uuid4()
    with SessionLocal() as db:
        role = Role(id=uuid.uuid4(), name="admin")
        user = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            full_name="Administrador",
            role=role,
        )
        category = Category(id=uuid.uuid4(), name="Categoria", slug="categoria")
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id,
            product_id=product.id,
            sku="STATUS-1",
            price_cents=1000,
            size="M",
        )
        db.add_all([user, category, product, variant])
        db.commit()
        db.add(
            Inventory(
                id=uuid.uuid4(),
                variant_id=variant_id,
                quantity=10,
                low_stock_threshold=1,
            )
        )
        db.commit()
    return str(variant_id)


def admin_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        f"{BASE_URL}/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    client.headers.update({"X-CSRF-Token": client.cookies.get("csrf_token", "")})
    return client


def create_order(variant_id: str) -> dict:
    client = TestClient(create_app())
    response = client.post(
        f"{BASE_URL}/store/checkout",
        json={
            "customer_name": "Cliente",
            "customer_email": "cliente@example.com",
            "items": [{"variant_id": variant_id, "quantity": 1}],
        },
    )
    assert response.status_code == 201
    return response.json()


def transition(client: TestClient, order_id: str, status: str, note: str | None = None):
    payload = {"status": status}
    if note is not None:
        payload["note"] = note
    return client.post(f"{BASE_URL}/admin/orders/{order_id}/status", json=payload)


def history(client: TestClient, order_id: str):
    return client.get(f"{BASE_URL}/admin/orders/{order_id}/status-history")


def test_new_order_starts_aguardando_pagamento_with_initial_history(clean_db) -> None:
    variant_id = seed(clean_db)
    created = create_order(variant_id)
    order_id = created["order"]["id"]
    client = admin_client()

    detail = client.get(f"{BASE_URL}/admin/orders/{order_id}")
    hist = history(client, order_id)

    assert detail.status_code == 200
    assert detail.json()["status"] == "aguardando_pagamento"
    assert hist.status_code == 200
    items = hist.json()["items"]
    assert len(items) == 1
    assert items[0]["from_status"] is None
    assert items[0]["to_status"] == "aguardando_pagamento"
    assert items[0]["actor_type"] == "system"
    assert items[0]["actor_email"] is None
    assert items[0]["note"] is None


def test_happy_path_to_entregue_with_customer_approval(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    steps = [
        ("pagamento_confirmado", "Pagamento ok"),
        ("aguardando_inicio_producao", None),
        ("em_producao", "Iniciada"),
        ("aguardando_aprovacao_cliente", "Fotos enviadas"),
        ("producao_concluida", "Aprovado"),
        ("preparando_envio", None),
        ("enviado", "Postado"),
        ("entregue", "Recebido"),
    ]
    for status, note in steps:
        response = transition(client, order_id, status, note)
        assert response.status_code == 200, response.json()
        assert response.json()["status"] == status

    hist_items = history(client, order_id).json()["items"]
    assert [item["to_status"] for item in hist_items] == [
        "aguardando_pagamento",
        "pagamento_confirmado",
        "aguardando_inicio_producao",
        "em_producao",
        "aguardando_aprovacao_cliente",
        "producao_concluida",
        "preparando_envio",
        "enviado",
        "entregue",
    ]
    assert hist_items[1]["from_status"] == "aguardando_pagamento"
    assert hist_items[1]["actor_type"] == "admin"
    assert hist_items[1]["actor_email"] == EMAIL
    assert hist_items[1]["note"] == "Pagamento ok"
    assert hist_items[-1]["to_status"] == "entregue"


def test_pronta_entrega_skips_production(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    assert transition(client, order_id, "pagamento_confirmado").status_code == 200
    response = transition(client, order_id, "preparando_envio")

    assert response.status_code == 200
    assert response.json()["status"] == "preparando_envio"


def test_adjustment_round_loops_back_to_production(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    for status in [
        "pagamento_confirmado",
        "aguardando_inicio_producao",
        "em_producao",
        "aguardando_aprovacao_cliente",
        "em_producao",
        "aguardando_aprovacao_cliente",
        "producao_concluida",
    ]:
        response = transition(client, order_id, status)
        assert response.status_code == 200, (status, response.json())

    items = history(client, order_id).json()["items"]
    to_statuses = [item["to_status"] for item in items]
    assert to_statuses.count("em_producao") == 2
    assert to_statuses.count("aguardando_aprovacao_cliente") == 2


def test_invalid_transition_returns_409_and_does_not_change_state(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    response = transition(client, order_id, "enviado")

    assert response.status_code == 409
    body = response.json()["error"]
    assert body["code"] == "INVALID_STATUS_TRANSITION"
    assert "aguardando_pagamento" in body["message"]
    assert "enviado" in body["message"]

    detail = client.get(f"{BASE_URL}/admin/orders/{order_id}")
    assert detail.json()["status"] == "aguardando_pagamento"
    items = history(client, order_id).json()["items"]
    assert len(items) == 1


def test_terminal_state_cannot_transition(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()
    assert transition(client, order_id, "cancelado").status_code == 200

    response = transition(client, order_id, "pagamento_confirmado")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    items = history(client, order_id).json()["items"]
    assert [item["to_status"] for item in items] == [
        "aguardando_pagamento",
        "cancelado",
    ]


def test_cannot_cancel_in_production(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()
    for status in ["pagamento_confirmado", "aguardando_inicio_producao", "em_producao"]:
        assert transition(client, order_id, status).status_code == 200

    response = transition(client, order_id, "cancelado")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    detail = client.get(f"{BASE_URL}/admin/orders/{order_id}")
    assert detail.json()["status"] == "em_producao"


def test_unknown_status_returns_422(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    response = transition(client, order_id, "voando")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_ORDER_STATUS"
    items = history(client, order_id).json()["items"]
    assert len(items) == 1


def test_transition_requires_admin_auth(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = TestClient(create_app())

    response = transition(client, order_id, "pagamento_confirmado")

    assert response.status_code == 401


def test_history_requires_admin_auth(clean_db) -> None:
    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = TestClient(create_app())

    response = history(client, order_id)

    assert response.status_code == 401


def test_idempotency_replay_does_not_duplicate_history(clean_db) -> None:
    variant_id = seed(clean_db)
    key = str(uuid.uuid4())
    payload = {
        "customer_name": "Cliente",
        "customer_email": "cliente@example.com",
        "items": [{"variant_id": variant_id, "quantity": 1}],
    }
    store = TestClient(create_app())
    first = store.post(f"{BASE_URL}/store/checkout", json=payload, headers={"Idempotency-Key": key})
    second = store.post(f"{BASE_URL}/store/checkout", json=payload, headers={"Idempotency-Key": key})
    assert first.status_code == 201
    assert second.status_code == 201
    order_id = first.json()["order"]["id"]
    assert second.json()["order"]["id"] == order_id

    client = admin_client()
    items = history(client, order_id).json()["items"]
    assert len(items) == 1
    assert items[0]["to_status"] == "aguardando_pagamento"


def test_updated_at_advances_on_every_status_transition(clean_db) -> None:
    from datetime import datetime, timedelta, timezone

    from app.db.session import SessionLocal
    from app.models.order import Order

    variant_id = seed(clean_db)
    order_id = create_order(variant_id)["order"]["id"]
    client = admin_client()

    with SessionLocal() as db:
        baseline = db.get(Order, uuid.UUID(order_id)).updated_at
    assert baseline.tzinfo is not None

    # Coloca o updated_at no passado para evitar dependencia da resolucao do relogio.
    past = datetime.now(timezone.utc) - timedelta(days=1)
    with SessionLocal() as db:
        order = db.get(Order, uuid.UUID(order_id))
        order.updated_at = past
        db.commit()

    previous = past
    for status in ("pagamento_confirmado", "aguardando_inicio_producao", "em_producao"):
        response = transition(client, order_id, status)
        assert response.status_code == 200, response.json()
        with SessionLocal() as db:
            current = db.get(Order, uuid.UUID(order_id)).updated_at
        assert current.astimezone(timezone.utc) > previous.astimezone(timezone.utc)
        previous = current


def test_public_order_exposes_status_and_updated_at_without_internal_fields(clean_db) -> None:
    variant_id = seed(clean_db)
    created = create_order(variant_id)
    order_id = created["order"]["id"]
    token = created["access_token"]

    response = TestClient(create_app()).get(
        f"{BASE_URL}/store/orders/{order_id}", headers={"X-Order-Token": token}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "aguardando_pagamento"
    assert "updated_at" in body
    assert "created_at" in body
    # Sem campos internos/sensiveis
    assert "customer_email" not in body
    assert "customer_name" not in body
    assert "note" not in str(body)
    assert "actor_email" not in str(body)
    assert "history" not in body


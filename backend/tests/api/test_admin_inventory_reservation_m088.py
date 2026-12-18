import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import create_app
from app.models.audit_event import AuditEvent
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.login_attempt import LoginAttempt
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_status_history import OrderStatusHistory
from app.models.product import Product
from app.models.product_variant import ProductVariant
from app.models.stock_reservation import StockReservation
from app.models.user import Role, User, UserSession

EMAIL = "admin@example.com"
PASSWORD = "Senha@123"
BASE_URL = "/api/v1/admin/inventory"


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
        db.query(LoginAttempt).delete()
        db.query(UserSession).delete()
        db.query(User).delete()
        db.query(Role).delete()
        db.commit()
    Base.metadata.drop_all(engine)


def seed_user_and_variant(*, stock: int = 5) -> uuid.UUID:
    variant_id = uuid.uuid4()
    with SessionLocal() as db:
        role = db.query(Role).filter(Role.name == "admin").first()
        if role is None:
            role = Role(id=uuid.uuid4(), name="admin")
            db.add(role)
            db.flush()
        user = db.query(User).filter(User.email == EMAIL).first()
        if user is None:
            user = User(
                id=uuid.uuid4(),
                email=EMAIL,
                password_hash=hash_password(PASSWORD),
                full_name="Administrador",
                role=role,
            )
            db.add(user)
            db.flush()
        category = Category(id=uuid.uuid4(), name="Categoria", slug=f"cat-{uuid.uuid4().hex[:6]}")
        product = Product(id=uuid.uuid4(), category_id=category.id, name="Produto")
        variant = ProductVariant(
            id=variant_id, product_id=product.id, sku=f"SKU-{uuid.uuid4().hex[:6]}", price_cents=900
        )
        db.add_all([user, category, product, variant])
        db.flush()
        db.add(Inventory(id=uuid.uuid4(), variant_id=variant_id, quantity=stock, low_stock_threshold=0))
        db.commit()
    return variant_id


def authenticated_client() -> TestClient:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/admin/auth/login", json={"email": EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    return client


def csrf_header(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token")}


def test_inventory_admin_exposes_reserved_and_available(clean_db) -> None:
    variant_id = seed_user_and_variant(stock=5)
    client = authenticated_client()

    # cria reserva ativa manual para refletir no resumo
    with SessionLocal() as db:
        # precisa de pedido/item minimos? Nao: vamos reservar via checkout real pelo servico para manter integridade
        pass

    # usa checkout real para criar reserva ativa
    from app.schemas.order import CheckoutInput
    from app.services.order import OrderService
    with SessionLocal() as db:
        OrderService(db).checkout(
            CheckoutInput(
                customer_name="Cliente",
                customer_email="c@example.com",
                items=[{"variant_id": variant_id, "quantity": 2}],
                payment_method="pix",
            )
        )

    listed = client.get(BASE_URL)
    assert listed.status_code == 200
    body = listed.json()["items"]
    assert len(body) == 1
    row = body[0]
    assert row["quantity"] == 5
    assert row["reserved_quantity"] == 2
    assert row["available_quantity"] == 3


def test_manual_movement_respects_reserved_and_reports_details(clean_db) -> None:
    variant_id = seed_user_and_variant(stock=5)
    client = authenticated_client()
    headers = csrf_header(client)

    # cria reserva ativa de 2
    from app.schemas.order import CheckoutInput
    from app.services.order import OrderService
    with SessionLocal() as db:
        OrderService(db).checkout(
            CheckoutInput(
                customer_name="Cliente",
                customer_email="c@example.com",
                items=[{"variant_id": variant_id, "quantity": 2}],
                payment_method="pix",
            )
        )

    inv_id = client.get(BASE_URL).json()["items"][0]["id"]

    # invade reserva (pede 4, disponivel 3) => 409 com detalhe e sem alterar fisico
    resp = client.post(
        f"{BASE_URL}/{inv_id}/movements",
        json={"movement_type": "saida", "quantity": 4, "notes": "x"},
        headers=headers,
    )
    assert resp.status_code == 409
    err = resp.json()["error"]
    assert err["code"] == "INSUFFICIENT_STOCK"
    assert err["message"] == "Saldo insuficiente: ha estoque reservado para pedidos em andamento."
    assert err["details"]["quantity"] == 5
    assert err["details"]["reserved_quantity"] == 2
    assert err["details"]["available_quantity"] == 3
    assert err["details"]["requested_quantity"] == 4

    after = client.get(BASE_URL).json()["items"][0]
    assert after["quantity"] == 5
    assert after["reserved_quantity"] == 2
    assert after["available_quantity"] == 3

    # ate o limite do disponivel passa
    ok = client.post(
        f"{BASE_URL}/{inv_id}/movements",
        json={"movement_type": "saida", "quantity": 3, "notes": "ok"},
        headers=headers,
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["quantity"] == 2
    assert body["reserved_quantity"] == 2
    assert body["available_quantity"] == 0

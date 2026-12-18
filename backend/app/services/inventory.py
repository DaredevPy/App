import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.repositories.audit import AuditRepository
from app.repositories.inventory import InventoryRepository
from app.repositories.product_variants import ProductVariantRepository
from app.services.stock_reservation import StockReservationService


class InventoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.inventory = InventoryRepository(db)
        self.variants = ProductVariantRepository(db)

    def list_all(self) -> list[Inventory]:
        return self.inventory.list_all()

    def list_low_stock(self):
        return self.inventory.list_low_stock()

    def get(self, inventory_id: uuid.UUID) -> Inventory:
        record = self.inventory.get_by_id(inventory_id)
        if record is None:
            raise ApiError(
                status_code=404,
                code="INVENTORY_NOT_FOUND",
                message="Saldo de estoque nao encontrado.",
            )
        return record

    def get_by_variant(self, variant_id: uuid.UUID) -> Inventory:
        record = self.inventory.get_by_variant(variant_id)
        if record is None:
            raise ApiError(
                status_code=404,
                code="INVENTORY_NOT_FOUND",
                message="Saldo de estoque nao encontrado para a variacao.",
            )
        return record

    def initialize(
        self,
        variant_id: uuid.UUID,
        quantity: int,
        low_stock_threshold: int,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Inventory:
        if self.variants.get_by_id(variant_id) is None:
            raise ApiError(
                status_code=404,
                code="VARIANT_NOT_FOUND",
                message="Variacao nao encontrada.",
            )
        if self.inventory.get_by_variant(variant_id) is not None:
            raise ApiError(
                status_code=409,
                code="INVENTORY_EXISTS",
                message="Esta variacao ja possui saldo de estoque.",
            )
        if quantity < 0 or low_stock_threshold < 0:
            raise ApiError(
                status_code=422,
                code="INVALID_QUANTITY",
                message="Quantidades nao podem ser negativas.",
            )

        record = self.inventory.add(
            Inventory(
                id=uuid.uuid4(),
                variant_id=variant_id,
                quantity=quantity,
                low_stock_threshold=low_stock_threshold,
            )
        )
        self.inventory.add_movement(
            InventoryMovement(
                id=uuid.uuid4(),
                inventory_id=record.id,
                movement_type="entrada_inicial",
                quantity=quantity,
                notes=None,
            )
        )
        AuditRepository(self.db).record(
            "INVENTORY_INITIALIZED",
            actor_id=actor_id,
            actor_email=actor_email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"inventory_id": str(record.id), "quantity": quantity},
        )
        self.db.commit()
        return record

    def record_movement(
        self,
        inventory_id: uuid.UUID,
        movement_type: str,
        quantity: int,
        notes: str | None,
        *,
        actor_id: uuid.UUID,
        actor_email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> Inventory:
        if movement_type not in {"entrada", "saida", "perda"}:
            raise ApiError(
                status_code=422,
                code="INVALID_MOVEMENT_TYPE",
                message="Tipo de movimentacao invalido.",
            )
        if quantity <= 0:
            raise ApiError(
                status_code=422,
                code="INVALID_QUANTITY",
                message="Quantidade deve ser maior que zero.",
            )

        record = self.get(inventory_id)
        delta = quantity if movement_type == "entrada" else -quantity
        now = datetime.now(timezone.utc)
        try:
            # Trava a linha do estoque para evitar corrida com checkout/confirmacao.
            locked = self.db.scalar(
                select(Inventory).where(Inventory.id == record.id).with_for_update()
            )
            if locked is None:
                raise ApiError(
                    status_code=404,
                    code="INVENTORY_NOT_FOUND",
                    message="Saldo de estoque nao encontrado.",
                )

            if movement_type in {"saida", "perda"}:
                # Expira reservas vencidas (preguicoso) e bloqueia invasao de reserva ativa.
                reservation_service = StockReservationService(self.db)
                reservation_service.expire_due_for_variant(locked.variant_id, now=now)
                reserved = reservation_service.active_reserved_quantity(
                    locked.variant_id, now=now
                )
                available = locked.quantity - reserved
                if quantity > available:
                    raise ApiError(
                        status_code=409,
                        code="INSUFFICIENT_STOCK",
                        message=(
                            "Saldo insuficiente: ha estoque reservado para pedidos em andamento."
                        ),
                        details={
                            "quantity": locked.quantity,
                            "reserved_quantity": reserved,
                            "available_quantity": max(available, 0),
                            "requested_quantity": quantity,
                        },
                    )

            new_quantity = locked.quantity + delta
            if new_quantity < 0:
                raise ApiError(
                    status_code=409,
                    code="INSUFFICIENT_STOCK",
                    message="Saldo insuficiente para a movimentacao.",
                )

            locked.quantity = new_quantity
            self.inventory.add_movement(
                InventoryMovement(
                    id=uuid.uuid4(),
                    inventory_id=locked.id,
                    movement_type=movement_type,
                    quantity=quantity,
                    notes=notes,
                )
            )
            AuditRepository(self.db).record(
                "INVENTORY_MOVEMENT_RECORDED",
                actor_id=actor_id,
                actor_email=actor_email,
                ip_address=ip_address,
                user_agent=user_agent,
                details={
                    "inventory_id": str(locked.id),
                    "movement_type": movement_type,
                    "quantity": quantity,
                    "resulting_quantity": new_quantity,
                },
            )
            self.db.commit()
            self.db.refresh(locked)
            return locked
        except Exception:
            self.db.rollback()
            raise

    def debit(
        self, variant_id: uuid.UUID, quantity: int, *, commit: bool = True
    ) -> Inventory:
        if quantity <= 0:
            raise ApiError(
                status_code=422,
                code="INVALID_QUANTITY",
                message="Quantidade deve ser maior que zero.",
            )
        record = self.get_by_variant(variant_id)
        statement = (
            update(Inventory)
            .where(
                Inventory.id == record.id,
                Inventory.quantity >= quantity,
            )
            .values(quantity=Inventory.quantity - quantity)
        )
        result = self.db.execute(statement)
        if result.rowcount != 1:
            raise ApiError(
                status_code=409,
                code="INSUFFICIENT_STOCK",
                message="Saldo insuficiente para a variacao.",
            )

        self.inventory.add_movement(
            InventoryMovement(
                id=uuid.uuid4(),
                inventory_id=record.id,
                movement_type="saida",
                quantity=quantity,
                notes="baixa automatica",
            )
        )
        AuditRepository(self.db).record(
            "INVENTORY_DEBITED",
            actor_id=None,
            actor_email=None,
            ip_address=None,
            user_agent=None,
            details={
                "inventory_id": str(record.id),
                "quantity": quantity,
            },
        )
        if commit:
            self.db.commit()
            self.db.refresh(record)
        return record

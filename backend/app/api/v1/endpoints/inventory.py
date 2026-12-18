import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.db.session import get_db
from app.repositories.inventory import InventoryRepository
from app.schemas.inventory import (
    InventoryCreate,
    InventoryListResponse,
    InventoryResponse,
    LowStockItemResponse,
    LowStockResponse,
    MovementCreate,
    MovementListResponse,
    MovementResponse,
)
from app.services.inventory import InventoryService

router = APIRouter(prefix="/admin/inventory", tags=["inventory"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


def _inventory_response(record, *, db: Session) -> InventoryResponse:
    from app.services.stock_reservation import StockReservationService

    reservation_service = StockReservationService(db)
    reserved = reservation_service.active_reserved_quantity(record.variant_id)
    available = record.quantity - reserved
    return InventoryResponse(
        id=record.id,
        variant_id=record.variant_id,
        quantity=record.quantity,
        reserved_quantity=reserved,
        available_quantity=max(available, 0),
        low_stock_threshold=record.low_stock_threshold,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("", response_model=InventoryListResponse)
def list_inventory(
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> InventoryListResponse:
    records = InventoryService(db).list_all()
    return InventoryListResponse(items=[_inventory_response(record, db=db) for record in records])


@router.post("", response_model=InventoryResponse, status_code=201)
def initialize_inventory(
    payload: InventoryCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    ip_address, user_agent = _client_info(request)
    record = InventoryService(db).initialize(
        payload.variant_id,
        payload.quantity,
        payload.low_stock_threshold,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return _inventory_response(record, db=db)


@router.get("/alerts/low-stock", response_model=LowStockResponse)
def list_low_stock(
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> LowStockResponse:
    rows = InventoryService(db).list_low_stock()
    return LowStockResponse(
        items=[
            LowStockItemResponse(
                inventory_id=record.id,
                variant_id=variant.id,
                sku=variant.sku,
                product_name=product.name,
                quantity=record.quantity,
                low_stock_threshold=record.low_stock_threshold,
            )
            for record, variant, product in rows
        ],
        total=len(rows),
    )


@router.get("/{inventory_id}/movements", response_model=MovementListResponse)
def list_movements(
    inventory_id: uuid.UUID,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> MovementListResponse:
    service = InventoryService(db)
    service.get(inventory_id)
    movements = InventoryRepository(db).list_movements(inventory_id)
    return MovementListResponse(
        items=[MovementResponse.model_validate(movement) for movement in movements]
    )


@router.post("/{inventory_id}/movements", response_model=InventoryResponse)
def record_movement(
    inventory_id: uuid.UUID,
    payload: MovementCreate,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    ip_address, user_agent = _client_info(request)
    record = InventoryService(db).record_movement(
        inventory_id,
        payload.movement_type,
        payload.quantity,
        payload.notes,
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return _inventory_response(record, db=db)

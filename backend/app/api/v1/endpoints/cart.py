from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.cart import CartValidationInput, CartValidationResponse
from app.services.cart import CartService

router = APIRouter(prefix="/store/cart", tags=["storefront"])


@router.post("/validate", response_model=CartValidationResponse)
def validate_cart(
    payload: CartValidationInput, db: Session = Depends(get_db)
) -> CartValidationResponse:
    return CartService(db).validate(payload)

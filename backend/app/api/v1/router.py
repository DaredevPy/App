from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    admin_orders,
    auth,
    cart,
    checkout,
    categories,
    catalog,
    coupons,
    health,
    inventory,
    product_variants,
    products,
    reports,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(admin.router)
router.include_router(admin_orders.router)
router.include_router(categories.router)
router.include_router(products.router)
router.include_router(product_variants.router)
router.include_router(catalog.router)
router.include_router(cart.router)
router.include_router(checkout.router)
router.include_router(coupons.router)
router.include_router(inventory.router)
router.include_router(reports.router)

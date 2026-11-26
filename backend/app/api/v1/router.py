from fastapi import APIRouter, Depends

from app.api.deps import audit_admin_read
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
read_audit = [Depends(audit_admin_read)]
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(admin.router, dependencies=read_audit)
router.include_router(admin_orders.router, dependencies=read_audit)
router.include_router(categories.router, dependencies=read_audit)
router.include_router(products.router, dependencies=read_audit)
router.include_router(product_variants.router, dependencies=read_audit)
router.include_router(catalog.router)
router.include_router(cart.router)
router.include_router(checkout.router)
router.include_router(coupons.router, dependencies=read_audit)
router.include_router(inventory.router, dependencies=read_audit)
router.include_router(reports.router, dependencies=read_audit)

from fastapi import FastAPI

from app.api.v1.endpoints.health import read_health
from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.core.exceptions import ApiError, api_error_handler
from app.core.logging import CorrelationIdMiddleware, configure_logging
from app.schemas.health import HealthResponse


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.debug)

    app = FastAPI(title="Loja Virtual", version="0.1.0")
    app.add_middleware(CorrelationIdMiddleware)
    app.add_exception_handler(ApiError, api_error_handler)
    app.include_router(api_v1_router, prefix="/api/v1")
    app.add_api_route(
        "/health",
        read_health,
        methods=["GET"],
        response_model=HealthResponse,
        tags=["health"],
    )
    return app


app = create_app()

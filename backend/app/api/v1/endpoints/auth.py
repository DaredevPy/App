import secrets

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, CSRF_COOKIE_NAME, get_current_admin
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.repositories.audit import AuditRepository
from app.repositories.sessions import SessionRepository
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    MeResponse,
    SessionInfo,
    UserInfo,
)
from app.services.auth import AuthService

router = APIRouter(prefix="/admin/auth", tags=["authentication"])


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    ip_address, user_agent = _client_info(request)
    user, token = AuthService(db, settings).login(
        payload.email,
        payload.password,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_minutes * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=secrets.token_urlsafe(24),
        max_age=settings.session_ttl_minutes * 60,
        httponly=False,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )
    return LoginResponse(
        user=UserInfo(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.name,
        )
    )


@router.get("/me", response_model=MeResponse)
def me(
    context: AdminContext = Depends(get_current_admin),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    return MeResponse(
        user=UserInfo(
            id=context.user.id,
            email=context.user.email,
            full_name=context.user.full_name,
            role=context.user.role.name,
        ),
        session=SessionInfo(
            expires_at=context.session.expires_at,
            idle_timeout_minutes=settings.session_idle_timeout_minutes,
        ),
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    response: Response,
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    ip_address, user_agent = _client_info(request)
    SessionRepository(db).revoke(context.session)
    AuditRepository(db).record(
        "LOGOUT",
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
        details={"reason": "user_initiated"},
    )
    db.commit()
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
    return LogoutResponse(logged_out=True)

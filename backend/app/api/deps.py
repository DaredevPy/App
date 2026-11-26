import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ApiError
from app.core.security import hash_token
from app.db.session import get_db
from app.models.user import User, UserSession
from app.repositories.audit import AuditRepository
from app.repositories.sessions import SessionRepository
from app.repositories.users import UserRepository

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
ALLOWED_ROLES = {"admin", "manager"}


@dataclass
class AdminContext:
    user: User
    session: UserSession


def _client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = (request.headers.get("user-agent") or "")[:500] or None
    ip_address = request.client.host if request.client else None
    return ip_address, user_agent


def get_current_admin(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminContext:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Sessao ausente ou invalida.",
        )

    sessions = SessionRepository(db)
    session = sessions.get_active_by_token_hash(hash_token(token))
    if session is None:
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Sessao ausente ou invalida.",
        )

    user = UserRepository(db).get_by_id(session.user_id)
    if user is None or not user.is_active:
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Sessao ausente ou invalida.",
        )

    ip_address, user_agent = _client_info(request)
    audit = AuditRepository(db)
    last_seen = session.last_seen_at
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - last_seen > timedelta(
        minutes=settings.session_idle_timeout_minutes
    ):
        audit.record(
            "SESSION_EXPIRED",
            actor_id=user.id,
            actor_email=user.email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"reason": "idle_timeout"},
        )
        sessions.revoke(session)
        db.commit()
        raise ApiError(
            status_code=401,
            code="SESSION_EXPIRED",
            message="Sessao expirada.",
        )

    if user.role.name not in ALLOWED_ROLES:
        audit.record(
            "ACCESS_DENIED",
            actor_id=user.id,
            actor_email=user.email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"path": request.url.path, "role": user.role.name},
        )
        db.commit()
        raise ApiError(
            status_code=403,
            code="FORBIDDEN",
            message="Permissao insuficiente.",
        )

    if request.method in UNSAFE_METHODS:
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get(CSRF_HEADER_NAME)
        if (
            not csrf_cookie
            or not csrf_header
            or not secrets.compare_digest(csrf_cookie, csrf_header)
        ):
            audit.record(
                "CSRF_REJECTED",
                actor_id=user.id,
                actor_email=user.email,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"path": request.url.path},
            )
            db.commit()
            raise ApiError(
                status_code=403,
                code="CSRF_INVALID",
                message="Token CSRF invalido.",
            )

    sessions.touch(session)
    db.commit()
    return AdminContext(user=user, session=session)


def audit_admin_read(
    request: Request,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> None:
    if request.method != "GET":
        return
    ip_address, user_agent = _client_info(request)
    AuditRepository(db).record(
        "ADMIN_READ",
        actor_id=context.user.id,
        actor_email=context.user.email,
        ip_address=ip_address,
        user_agent=user_agent,
        details={"path": request.url.path},
    )
    db.commit()

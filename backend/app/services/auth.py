from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ApiError
from app.core.security import generate_session_token, hash_token, verify_password
from app.models.user import User
from app.repositories.audit import AuditRepository
from app.repositories.login_attempts import LoginAttemptRepository
from app.repositories.sessions import SessionRepository
from app.repositories.users import UserRepository


class AuthService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def login(
        self,
        email: str,
        password: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, str]:
        normalized_email = email.strip().lower()
        attempts = LoginAttemptRepository(self.db)
        audit = AuditRepository(self.db)
        now = datetime.now(timezone.utc)
        window_start = now - timedelta(minutes=self.settings.login_block_minutes)
        if (
            attempts.count_recent_failures(normalized_email, window_start)
            >= self.settings.login_max_attempts
        ):
            audit.record(
                "LOGIN_BLOCKED",
                actor_email=normalized_email,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"block_minutes": self.settings.login_block_minutes},
            )
            self.db.commit()
            raise ApiError(
                status_code=429,
                code="TOO_MANY_ATTEMPTS",
                message="Muitas tentativas de login. Tente novamente mais tarde.",
                details={"block_minutes": self.settings.login_block_minutes},
            )

        user = UserRepository(self.db).get_by_email(normalized_email)
        if user is None or not user.is_active or not verify_password(
            password, user.password_hash
        ):
            audit.record(
                "LOGIN_FAILED",
                actor_id=user.id if user is not None else None,
                actor_email=normalized_email,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"reason": "invalid_credentials"},
            )
            attempts.record_failure(normalized_email)
            self.db.commit()
            raise ApiError(
                status_code=401,
                code="INVALID_CREDENTIALS",
                message="Credenciais invalidas.",
            )

        token = generate_session_token()
        sessions = SessionRepository(self.db)
        sessions.delete_stale(window_start)
        sessions.create(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(minutes=self.settings.session_ttl_minutes),
        )
        user.last_login_at = now
        attempts.clear(normalized_email)
        audit.record(
            "LOGIN_SUCCESS",
            actor_id=user.id,
            actor_email=normalized_email,
            ip_address=ip_address,
            user_agent=user_agent,
            details={"role": user.role.name},
        )
        self.db.commit()
        return user, token

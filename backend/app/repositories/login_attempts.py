import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.login_attempt import LoginAttempt


class LoginAttemptRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def count_recent_failures(self, email: str, since: datetime) -> int:
        result = self.db.scalar(
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                LoginAttempt.email == email,
                LoginAttempt.success.is_(False),
                LoginAttempt.attempted_at >= since,
            )
        )
        return result or 0

    def record_failure(self, email: str) -> None:
        self.db.add(
            LoginAttempt(
                id=uuid.uuid4(),
                email=email,
                success=False,
                attempted_at=datetime.now(timezone.utc),
            )
        )

    def clear(self, email: str) -> None:
        self.db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))

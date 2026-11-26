import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models.user import UserSession


class SessionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, user_id: uuid.UUID, token_hash: str, expires_at: datetime
    ) -> UserSession:
        session = UserSession(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get_active_by_token_hash(self, token_hash: str) -> UserSession | None:
        now = datetime.now(timezone.utc)
        return self.db.scalar(
            select(UserSession).where(
                UserSession.token_hash == token_hash,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        )

    def revoke(self, session: UserSession) -> None:
        session.revoked_at = datetime.now(timezone.utc)
        self.db.flush()

    def touch(self, session: UserSession) -> None:
        session.last_seen_at = datetime.now(timezone.utc)
        self.db.flush()

    def delete_stale(self, before: datetime) -> int:
        result = self.db.execute(
            delete(UserSession).where(
                or_(
                    UserSession.revoked_at < before,
                    UserSession.expires_at < before,
                )
            )
        )
        return result.rowcount or 0

# Author: Amol Navgire
"""Authentication repository: users, refresh tokens, sessions."""

from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.repositories.base import BaseRepository
from app.models.models import User, RefreshToken, UserSession


class UserRepository(BaseRepository[User]):
    def __init__(self, session: Session):
        super().__init__(session, User)

    def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.lower())
        return self.session.scalar(stmt)


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    def __init__(self, session: Session):
        super().__init__(session, RefreshToken)

    def get_by_hash(self, token_hash: str) -> Optional[RefreshToken]:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self.session.scalar(stmt)

    def get_active_by_user(self, user_id: UUID) -> list[RefreshToken]:
        stmt = select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        return self.session.scalars(stmt).all()

    def revoke_all_for_user(self, user_id: UUID) -> int:
        from datetime import datetime, timezone
        tokens = self.get_active_by_user(user_id)
        count = 0
        for token in tokens:
            token.revoked_at = token.revoked_at or datetime.now(timezone.utc)
            self.session.add(token)
            count += 1
        self.session.flush()
        return count


class UserSessionRepository(BaseRepository[UserSession]):
    def __init__(self, session: Session):
        super().__init__(session, UserSession)

    def get_by_access_jti(self, jti: str) -> Optional[UserSession]:
        stmt = select(UserSession).where(UserSession.access_token_jti == jti)
        return self.session.scalar(stmt)

    def get_active_for_user(self, user_id: UUID) -> list[UserSession]:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        stmt = select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        return self.session.scalars(stmt).all()

    def revoke_for_user(self, user_id: UUID) -> int:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        sessions = self.session.scalars(
            select(UserSession).where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
            )
        ).all()
        count = 0
        for session_obj in sessions:
            session_obj.revoked_at = now
            self.session.add(session_obj)
            count += 1
        self.session.flush()
        return count
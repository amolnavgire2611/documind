# Author: Amol Navgire
"""Conversation repository with user-scoped authorization."""

from typing import Optional, Sequence
from uuid import UUID
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select, func, or_

from app.repositories.base import BaseRepository
from app.models.models import Conversation, Message, User
from app.services.authorization import conversation_access_condition


class ConversationRepository(BaseRepository[Conversation]):
    """Repository for Conversation entities with ownership enforcement."""

    def __init__(self, session: Session):
        super().__init__(session, Conversation)

    def get_owned(self, id: UUID, user: User) -> Optional[Conversation]:
        """Get a conversation only if it belongs to the user."""
        stmt = (
            select(Conversation)
            .where(Conversation.id == id, conversation_access_condition(user))
            .options(selectinload(Conversation.messages))
        )
        return self.session.scalar(stmt)

    def get_multi_owned(
        self,
        user: User,
        *,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        archived: bool = False,
    ) -> tuple[Sequence[Conversation], int]:
        """List conversations owned by user with optional search and pagination."""
        stmt = select(Conversation).where(conversation_access_condition(user))
        count_stmt = select(func.count()).select_from(Conversation).where(
            conversation_access_condition(user)
        )

        if search:
            title_match = Conversation.title.icontains(search, autoescape=True)
            message_match = Conversation.id.in_(
                select(Message.conversation_id).where(Message.content.icontains(search, autoescape=True))
            )
            search_filter = or_(title_match, message_match)
            stmt = stmt.where(search_filter)
            count_stmt = count_stmt.where(search_filter)

        stmt = stmt.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit)
        items = self.session.scalars(stmt).all()
        total = self.session.scalar(count_stmt) or 0
        return items, total

    def create(self, obj_in: dict) -> Conversation:
        conv = Conversation(**obj_in)
        self.session.add(conv)
        self.session.flush()
        return conv

    def delete_owned(self, id: UUID, user: User) -> bool:
        conv = self.session.scalar(
            select(Conversation).where(Conversation.id == id, conversation_access_condition(user))
        )
        if conv:
            self.session.delete(conv)
            self.session.flush()
            return True
        return False

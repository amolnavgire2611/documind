# Author: Amol Navgire
"""Conversation domain service."""

from __future__ import annotations

import uuid
from typing import Optional
from sqlalchemy.orm import Session

from app.models.models import Conversation, Message, User
from app.services.authorization import can_manage_conversation, require_workspace_permission
from app.repositories.conversation import ConversationRepository


class ConversationService:
    def __init__(self, session: Session, user: User):
        self.session = session
        self.user = user
        self.repo = ConversationRepository(session)

    def create(self, title: str = "New conversation", workspace_id: uuid.UUID | None = None) -> Conversation:
        if workspace_id is not None:
            require_workspace_permission(self.session, self.user, workspace_id, "conversation.access")
        return self.repo.create({
            "owner_id": self.user.id,
            "title": title,
            "workspace_id": workspace_id,
        })

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
    ) -> tuple[list[Conversation], int]:
        return self.repo.get_multi_owned(
            self.user,
            skip=skip,
            limit=limit,
            search=search,
        )

    def get(self, conversation_id: uuid.UUID) -> Optional[Conversation]:
        return self.repo.get_owned(conversation_id, self.user)

    def rename(self, conversation_id: uuid.UUID, title: str) -> Optional[Conversation]:
        conv = self.repo.get_owned(conversation_id, self.user)
        if not conv or not can_manage_conversation(self.session, self.user, conv):
            return None
        conv.title = title
        self.session.add(conv)
        self.session.flush()
        return conv

    def delete(self, conversation_id: uuid.UUID) -> bool:
        conv = self.repo.get_owned(conversation_id, self.user)
        if not conv or not can_manage_conversation(self.session, self.user, conv):
            return False
        return self.repo.delete_owned(conversation_id, self.user)

    def add_message(
        self,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> Message:
        conv = self.repo.get_owned(conversation_id, self.user)
        if not conv:
            raise ValueError("Conversation not found")
        if role == "user" and conv.title in {"New conversation", "New question thread"}:
            conv.title = " ".join(content.split())[:120] or "New conversation"
            self.session.add(conv)
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            metadata_json=metadata,
        )
        self.session.add(msg)
        self.session.flush()
        return msg

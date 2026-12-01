# Author: Amol Navgire
"""Audit logging service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.models.models import AuditLog, User


class AuditService:
    def __init__(self, session: Session, user: Optional[User] = None):
        self.session = session
        self.user = user

    def log(
        self,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        *,
        details: Optional[dict] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        entry = AuditLog(
            user_id=self.user.id if self.user else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
            created_at=datetime.now(timezone.utc),
        )
        self.session.add(entry)
        self.session.commit()
        return entry

# Author: Amol Navgire
"""Usage tracking service for quotas and analytics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models.models import UsageRecord, User


class UsageService:
    def __init__(self, session: Session, user: User):
        self.session = session
        self.user = user

    def record(
        self,
        feature: str,
        quantity: int = 1,
        *,
        tokens_input: Optional[int] = None,
        tokens_output: Optional[int] = None,
        cost_cents: Optional[int] = None,
        metadata: Optional[dict] = None,
    ) -> UsageRecord:
        record = UsageRecord(
            user_id=self.user.id,
            feature=feature,
            quantity=quantity,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
            cost_cents=cost_cents,
            metadata_json=metadata,
            created_at=datetime.now(timezone.utc),
        )
        self.session.add(record)
        self.session.flush()
        return record

    def get_summary(self, feature: Optional[str] = None) -> dict:
        stmt = select(
            func.coalesce(func.sum(UsageRecord.quantity), 0),
            func.coalesce(func.sum(UsageRecord.tokens_input), 0),
            func.coalesce(func.sum(UsageRecord.tokens_output), 0),
            func.coalesce(func.sum(UsageRecord.cost_cents), 0),
        ).where(UsageRecord.user_id == self.user.id)
        if feature:
            stmt = stmt.where(UsageRecord.feature == feature)
        total, tokens_in, tokens_out, cost = self.session.execute(stmt).one()
        return {
            "feature": feature or "all",
            "total_requests": total,
            "tokens_input": tokens_in,
            "tokens_output": tokens_out,
            "cost_cents": cost,
        }

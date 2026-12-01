# Author: Amol Navgire
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import Notification, NotificationPreference, User
from app.schemas.schemas import (
    NotificationOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
    NotificationReadUpdate,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    statement = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        statement = statement.where(Notification.is_read.is_(False))
    return db.scalars(statement.order_by(Notification.created_at.desc()).limit(limit)).all()


@router.patch("/{notification_id}", response_model=NotificationOut)
def update_notification(
    notification_id: uuid.UUID,
    payload: NotificationReadUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = payload.is_read
    notification.read_at = datetime.now(timezone.utc) if payload.is_read else None
    db.commit()
    db.refresh(notification)
    return notification


@router.delete("/{notification_id}", status_code=204)
def delete_notification(
    notification_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = db.execute(
        delete(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Notification not found")
    db.commit()
    return Response(status_code=204)


@router.get("/preferences", response_model=list[NotificationPreferenceOut])
def list_notification_preferences(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.auth_service import DEFAULT_NOTIFICATION_CHANNELS
    rows = db.scalars(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    ).all()
    existing = {row.channel: row for row in rows}
    return [
        existing.get(channel)
        or NotificationPreference(
            user_id=user.id,
            channel=channel,
            enabled=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        for channel in DEFAULT_NOTIFICATION_CHANNELS
    ]


@router.patch("/preferences/{channel}", response_model=NotificationPreferenceOut)
def update_notification_preference(
    channel: str,
    payload: NotificationPreferenceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.auth_service import AuthService
    auth_service = AuthService(db)
    preference = auth_service.update_notification_preference(user.id, channel, payload.enabled)
    return preference

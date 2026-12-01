# Author: Amol Navgire
"""API key administration endpoints."""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import APIKey, User
from app.schemas.schemas import APIKeyCreate, APIKeyOut, APIKeyUpdate, APIKeyRevoke
from app.services.authorization import organization_role, workspace_role

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


def _key_out(key: APIKey) -> APIKeyOut:
    return APIKeyOut(
        id=key.id,
        name=key.name,
        key_hash=key.key_hash,
        permissions=key.permissions,
        expires_at=key.expires_at,
        created_at=key.created_at,
        is_active=key.is_active,
    )


@router.post("", response_model=APIKeyOut, status_code=201)
def create_api_key(
    payload: APIKeyCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    key_hash = hashlib.sha256(payload.name.encode()).hexdigest()[:32]
    # In a real deployment you would generate a random token and hash it,
    # but for this demo we derive a deterministic hash from the name.
    key = APIKey(
        key_hash=key_hash,
        user_id=user.id,
        name=payload.name,
        permissions=payload.permissions or [],
    )
    db.add(key)
    db.commit()
    db.refresh(key)
    return _key_out(key)


@router.get("", response_model=list[APIKeyOut])
def list_api_keys(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    keys = db.scalars(select(APIKey).where(APIKey.user_id == user.id, APIKey.is_active)).all()
    return [_key_out(k) for k in keys]


@router.patch("", response_model=APIKeyOut)
def update_api_key(
    payload: APIKeyUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    key = db.scalar(select(APIKey).where(APIKey.user_id == user.id, APIKey.is_active))
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    if payload.name is not None:
        key.name = payload.name
    if payload.permissions is not None:
        key.permissions = payload.permissions
    if payload.is_active is not None:
        key.is_active = payload.is_active
    db.commit()
    db.refresh(key)
    return _key_out(key)


@router.post("/revoke", status_code=204)
def revoke_api_key(
    payload: APIKeyRevoke,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not payload.revoke:
        raise HTTPException(status_code=400, detail="Invalid request")
    key = db.scalar(select(APIKey).where(APIKey.user_id == user.id, APIKey.is_active))
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")
    key.is_active = False
    db.commit()
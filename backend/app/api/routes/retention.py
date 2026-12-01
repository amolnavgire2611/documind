# Author: Amol Navgire
"""Retention policy endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import (
    RetentionPolicyCreate,
    RetentionPolicyOut,
    RetentionPolicyUpdate,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/retention", tags=["retention"])


def _get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


@router.get("/policies", response_model=list[RetentionPolicyOut])
def list_retention_policies(
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    return auth_service.get_retention_policies(user.id)


@router.post("/policies", response_model=RetentionPolicyOut, status_code=status.HTTP_201_CREATED)
def create_retention_policy(
    payload: RetentionPolicyCreate,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    return auth_service.create_retention_policy(
        user.id, payload.document_type, payload.retain_days, payload.action
    )


@router.patch("/policies/{document_type}", response_model=RetentionPolicyOut)
def update_retention_policy(
    document_type: str,
    payload: RetentionPolicyUpdate,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        return auth_service.update_retention_policy(
            user.id, document_type, payload.retain_days, payload.action
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/policies/{document_type}", status_code=status.HTTP_204_NO_CONTENT)
def delete_retention_policy(
    document_type: str,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        auth_service.delete_retention_policy(user.id, document_type)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None
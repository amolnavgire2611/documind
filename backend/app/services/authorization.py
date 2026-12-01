# Author: Amol Navgire
"""Tenant and role authorization helpers used by routes and retrieval."""

from __future__ import annotations

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models.models import (
    Conversation,
    Document,
    OrganizationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)


ORG_ADMIN_ROLES = frozenset({"super_admin", "org_admin"})
ORG_ROLES = frozenset({"org_admin", "manager", "employee", "viewer"})
WORKSPACE_ROLES = frozenset({"workspace_admin", "manager", "employee", "viewer"})

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "super_admin": frozenset({"*"}),
    "org_admin": frozenset({"*"}),
    "workspace_admin": frozenset({
        "document.upload", "document.view", "document.delete", "document.share", "document.download",
        "document.update", "document.retry", "conversation.access", "conversation.manage",
        "ai_studio.access", "knowledge_base.manage", "workspace.manage_members",
    }),
    "manager": frozenset({
        "document.upload", "document.view", "document.delete", "document.share", "document.download",
        "document.update", "document.retry", "conversation.access", "conversation.manage", "ai_studio.access",
    }),
    "employee": frozenset({
        "document.upload", "document.view", "document.download", "conversation.access", "ai_studio.access",
    }),
    "viewer": frozenset({"document.view", "document.download", "conversation.access"}),
}


def role_allows(role: str | None, permission: str) -> bool:
    if role is None:
        return False
    permissions = ROLE_PERMISSIONS.get(role, frozenset())
    return "*" in permissions or permission in permissions


def organization_role(db: Session, user: User, organization_id) -> str | None:
    return db.scalar(
        select(OrganizationMembership.role).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )


def workspace_role(db: Session, user: User, workspace_id) -> str | None:
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        return None
    org_role = organization_role(db, user, workspace.organization_id)
    if org_role in ORG_ADMIN_ROLES:
        return org_role
    return db.scalar(
        select(WorkspaceMembership.role).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == user.id,
        )
    )


def can_access_workspace(db: Session, user: User, workspace_id) -> bool:
    return workspace_role(db, user, workspace_id) is not None


def require_workspace_permission(db: Session, user: User, workspace_id, permission: str) -> str:
    role = workspace_role(db, user, workspace_id)
    if not role_allows(role, permission):
        raise PermissionError("Workspace permission denied")
    return role


def document_access_condition(user: User, permission: str = "document.view"):
    """SQL predicate for a document permission across private and shared collections."""
    admin_workspaces = (
        select(Workspace.id)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Workspace.organization_id)
        .where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.role.in_(ORG_ADMIN_ROLES),
        )
    )
    allowed_workspace_roles = [role for role in WORKSPACE_ROLES if role_allows(role, permission)]
    member_workspaces = select(WorkspaceMembership.workspace_id).where(
        WorkspaceMembership.user_id == user.id,
        WorkspaceMembership.role.in_(allowed_workspace_roles),
    )
    return or_(
        and_(Document.workspace_id.is_(None), Document.owner_id == user.id),
        Document.workspace_id.in_(member_workspaces),
        Document.workspace_id.in_(admin_workspaces),
    )


def conversation_access_condition(user: User):
    admin_workspaces = (
        select(Workspace.id)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Workspace.organization_id)
        .where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.role.in_(ORG_ADMIN_ROLES),
        )
    )
    member_workspaces = select(WorkspaceMembership.workspace_id).where(WorkspaceMembership.user_id == user.id)
    return or_(
        and_(Conversation.workspace_id.is_(None), Conversation.owner_id == user.id),
        Conversation.workspace_id.in_(member_workspaces),
        Conversation.workspace_id.in_(admin_workspaces),
    )


def document_role(db: Session, user: User, document: Document) -> str | None:
    if document.workspace_id is None:
        return "private_owner" if document.owner_id == user.id else None
    return workspace_role(db, user, document.workspace_id)


def can_access_document(db: Session, user: User, document: Document, permission: str) -> bool:
    role = document_role(db, user, document)
    if role == "private_owner":
        return True
    return role_allows(role, permission)


def can_manage_conversation(db: Session, user: User, conversation: Conversation) -> bool:
    if conversation.workspace_id is None:
        return conversation.owner_id == user.id
    return role_allows(workspace_role(db, user, conversation.workspace_id), "conversation.manage")


def can_manage_organization(db: Session, user: User, organization_id) -> bool:
    return organization_role(db, user, organization_id) in ORG_ADMIN_ROLES

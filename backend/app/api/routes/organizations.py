# Author: Amol Navgire
"""Organization and workspace administration endpoints."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import (
    Department,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    Conversation,
    Document,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.schemas.organizations import (
    DepartmentCreate,
    DepartmentOut,
    InvitationAccept,
    InvitationAcceptedOut,
    InvitationCreate,
    InvitationOut,
    OrganizationCreate,
    OrganizationMemberOut,
    OrganizationMemberRoleUpdate,
    OrganizationOut,
    OrganizationRename,
    WorkspaceCreate,
    WorkspaceMemberCreate,
    WorkspaceMemberOut,
    WorkspaceMemberRoleUpdate,
    WorkspaceOut,
)
from app.services.authorization import ORG_ADMIN_ROLES, organization_role, workspace_role


router = APIRouter(prefix="/organizations", tags=["organizations"])


def _organization(db: Session, user: User, organization_id: uuid.UUID, *, admin: bool = False) -> Organization:
    organization = db.get(Organization, organization_id)
    role = organization_role(db, user, organization_id)
    if not organization or role is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    if admin and role not in ORG_ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Organization administrator permission required")
    return organization


def _workspace(db: Session, user: User, organization_id: uuid.UUID, workspace_id: uuid.UUID, *, manage: bool = False) -> Workspace:
    workspace = db.get(Workspace, workspace_id)
    if not workspace or workspace.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Workspace not found")
    role = workspace_role(db, user, workspace_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if manage and role not in ORG_ADMIN_ROLES | {"workspace_admin"}:
        raise HTTPException(status_code=403, detail="Workspace administrator permission required")
    return workspace


def _member_out(user: User, role: str, created_at: datetime) -> WorkspaceMemberOut:
    return WorkspaceMemberOut(user_id=user.id, email=user.email, full_name=user.full_name, role=role, created_at=created_at)


@router.post("", response_model=OrganizationOut, status_code=201)
def create_organization(payload: OrganizationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    organization = Organization(name=payload.name.strip(), created_by=user.id)
    db.add(organization)
    db.flush()
    membership = OrganizationMembership(organization_id=organization.id, user_id=user.id, role="org_admin")
    db.add(membership)
    db.commit()
    db.refresh(organization)
    return OrganizationOut(id=organization.id, name=organization.name, role="org_admin", created_at=organization.created_at)


@router.get("", response_model=list[OrganizationOut])
def list_organizations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(
        select(Organization, OrganizationMembership.role)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Organization.id)
        .where(OrganizationMembership.user_id == user.id)
        .order_by(Organization.name)
    ).all()
    return [OrganizationOut(id=org.id, name=org.name, role=role, created_at=org.created_at) for org, role in rows]


@router.get("/{organization_id}", response_model=OrganizationOut)
def get_organization(organization_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    organization = _organization(db, user, organization_id)
    return OrganizationOut(id=organization.id, name=organization.name, role=organization_role(db, user, organization_id), created_at=organization.created_at)


@router.patch("/{organization_id}", response_model=OrganizationOut)
def rename_organization(organization_id: uuid.UUID, payload: OrganizationRename, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    organization = _organization(db, user, organization_id, admin=True)
    organization.name = payload.name.strip()
    db.commit()
    db.refresh(organization)
    return OrganizationOut(id=organization.id, name=organization.name, role="org_admin", created_at=organization.created_at)


@router.get("/{organization_id}/departments", response_model=list[DepartmentOut])
def list_departments(organization_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id)
    return db.scalars(select(Department).where(Department.organization_id == organization_id).order_by(Department.name)).all()


@router.post("/{organization_id}/departments", response_model=DepartmentOut, status_code=201)
def create_department(organization_id: uuid.UUID, payload: DepartmentCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    department = Department(organization_id=organization_id, name=payload.name.strip())
    db.add(department)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A department with that name already exists") from exc
    db.refresh(department)
    return department


@router.get("/{organization_id}/workspaces", response_model=list[WorkspaceOut])
def list_workspaces(organization_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id)
    role = organization_role(db, user, organization_id)
    stmt = select(Workspace).where(Workspace.organization_id == organization_id).order_by(Workspace.name)
    if role in ORG_ADMIN_ROLES:
        rows = [(item, role) for item in db.scalars(stmt).all()]
    else:
        rows = db.execute(
            select(Workspace, WorkspaceMembership.role)
            .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
            .where(Workspace.organization_id == organization_id, WorkspaceMembership.user_id == user.id)
            .order_by(Workspace.name)
        ).all()
    return [WorkspaceOut(id=item.id, organization_id=item.organization_id, department_id=item.department_id, name=item.name, role=member_role, created_at=item.created_at) for item, member_role in rows]


@router.post("/{organization_id}/workspaces", response_model=WorkspaceOut, status_code=201)
def create_workspace(organization_id: uuid.UUID, payload: WorkspaceCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    if payload.department_id is not None:
        department = db.scalar(select(Department).where(Department.id == payload.department_id, Department.organization_id == organization_id))
        if not department:
            raise HTTPException(status_code=404, detail="Department not found")
    workspace = Workspace(organization_id=organization_id, department_id=payload.department_id, name=payload.name.strip(), created_by=user.id)
    db.add(workspace)
    try:
        db.flush()
        db.add(WorkspaceMembership(workspace_id=workspace.id, user_id=user.id, role="workspace_admin"))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A workspace with that name already exists") from exc
    db.refresh(workspace)
    return WorkspaceOut(id=workspace.id, organization_id=workspace.organization_id, department_id=workspace.department_id, name=workspace.name, role="workspace_admin", created_at=workspace.created_at)


@router.delete("/{organization_id}/workspaces/{workspace_id}", status_code=204)
def delete_workspace(organization_id: uuid.UUID, workspace_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    workspace = _workspace(db, user, organization_id, workspace_id, manage=True)
    # Unlink shared documents and conversations so they become private rather than deleted.
    db.execute(Document.__table__.update().where(Document.workspace_id == workspace_id).values(workspace_id=None))
    db.execute(Conversation.__table__.update().where(Conversation.workspace_id == workspace_id).values(workspace_id=None))
    db.execute(delete(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id))
    db.delete(workspace)
    db.commit()
    return None

@router.get("/{organization_id}/members", response_model=list[OrganizationMemberOut])
def list_organization_members(organization_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    rows = db.execute(
        select(User, OrganizationMembership.role, OrganizationMembership.created_at)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(OrganizationMembership.organization_id == organization_id)
        .order_by(User.email)
    ).all()
    return [OrganizationMemberOut(user_id=member.id, email=member.email, full_name=member.full_name, role=role, created_at=created_at) for member, role, created_at in rows]


@router.patch("/{organization_id}/members/{member_id}", response_model=OrganizationMemberOut)
def update_organization_member(organization_id: uuid.UUID, member_id: uuid.UUID, payload: OrganizationMemberRoleUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == organization_id, OrganizationMembership.user_id == member_id))
    member = db.get(User, member_id)
    if not membership or not member:
        raise HTTPException(status_code=404, detail="Organization member not found")
    if membership.role == "org_admin" and payload.role != "org_admin":
        admins = db.scalar(select(func.count()).select_from(OrganizationMembership).where(OrganizationMembership.organization_id == organization_id, OrganizationMembership.role == "org_admin")) or 0
        if admins <= 1:
            raise HTTPException(status_code=409, detail="The organization must retain at least one administrator")
    membership.role = payload.role
    db.commit()
    return OrganizationMemberOut(user_id=member.id, email=member.email, full_name=member.full_name, role=membership.role, created_at=membership.created_at)


@router.delete("/{organization_id}/members/{member_id}", status_code=204)
def remove_organization_member(organization_id: uuid.UUID, member_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == organization_id, OrganizationMembership.user_id == member_id))
    if not membership:
        raise HTTPException(status_code=404, detail="Organization member not found")
    if membership.role in ORG_ADMIN_ROLES:
        admins = db.scalar(select(func.count()).select_from(OrganizationMembership).where(OrganizationMembership.organization_id == organization_id, OrganizationMembership.role.in_(ORG_ADMIN_ROLES))) or 0
        if admins <= 1:
            raise HTTPException(status_code=409, detail="The organization must retain at least one administrator")
    workspace_ids = select(Workspace.id).where(Workspace.organization_id == organization_id)
    db.execute(delete(WorkspaceMembership).where(WorkspaceMembership.workspace_id.in_(workspace_ids), WorkspaceMembership.user_id == member_id))
    db.delete(membership)
    db.commit()
    return None


@router.post("/{organization_id}/invitations", response_model=InvitationOut, status_code=201)
def create_invitation(organization_id: uuid.UUID, payload: InvitationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    email = str(payload.email).strip().casefold()
    existing_user = db.scalar(select(User).where(func.lower(User.email) == email))
    if existing_user and db.scalar(select(OrganizationMembership.id).where(OrganizationMembership.organization_id == organization_id, OrganizationMembership.user_id == existing_user.id)):
        raise HTTPException(status_code=409, detail="This user is already an organization member")
    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
    invitation = OrganizationInvitation(organization_id=organization_id, email=email, role=payload.role, token_hash=hashlib.sha256(raw_token.encode()).hexdigest(), expires_at=expires_at, created_by=user.id)
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return InvitationOut(id=invitation.id, email=invitation.email, role=invitation.role, token=raw_token, expires_at=invitation.expires_at)


@router.post("/invitations/accept", response_model=InvitationAcceptedOut)
def accept_invitation(payload: InvitationAccept, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    invitation = db.scalar(select(OrganizationInvitation).where(OrganizationInvitation.token_hash == token_hash))
    if not invitation or invitation.accepted_at is not None:
        raise HTTPException(status_code=404, detail="Invitation is invalid or has already been accepted")
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Invitation has expired")
    if user.email.strip().casefold() != invitation.email.casefold():
        raise HTTPException(status_code=403, detail="Invitation was issued to a different email address")
    organization = db.get(Organization, invitation.organization_id)
    if not organization:
        raise HTTPException(status_code=404, detail="Organization no longer exists")
    db.add(OrganizationMembership(organization_id=organization.id, user_id=user.id, role=invitation.role))
    invitation.accepted_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This user is already an organization member") from exc
    return InvitationAcceptedOut(organization_id=organization.id, organization_name=organization.name, role=invitation.role)


@router.delete("/{organization_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(organization_id: uuid.UUID, invitation_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _organization(db, user, organization_id, admin=True)
    invitation = db.scalar(select(OrganizationInvitation).where(OrganizationInvitation.id == invitation_id, OrganizationInvitation.organization_id == organization_id))
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found")
    db.delete(invitation)
    db.commit()
    return None


@router.get("/{organization_id}/workspaces/{workspace_id}/members", response_model=list[WorkspaceMemberOut])
def list_workspace_members(organization_id: uuid.UUID, workspace_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _workspace(db, user, organization_id, workspace_id, manage=True)
    rows = db.execute(
        select(User, WorkspaceMembership.role, WorkspaceMembership.created_at)
        .join(WorkspaceMembership, WorkspaceMembership.user_id == User.id)
        .where(WorkspaceMembership.workspace_id == workspace_id)
        .order_by(User.email)
    ).all()
    return [_member_out(member, role, created_at) for member, role, created_at in rows]


@router.post("/{organization_id}/workspaces/{workspace_id}/members", response_model=WorkspaceMemberOut, status_code=201)
def add_workspace_member(organization_id: uuid.UUID, workspace_id: uuid.UUID, payload: WorkspaceMemberCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _workspace(db, user, organization_id, workspace_id, manage=True)
    member = db.scalar(select(User).where(func.lower(User.email) == str(payload.email).casefold()))
    if not member:
        raise HTTPException(status_code=404, detail="Invite the user to the organization before adding them to a workspace")
    if organization_role(db, member, organization_id) is None:
        raise HTTPException(status_code=409, detail="Workspace members must belong to the organization")
    membership = WorkspaceMembership(workspace_id=workspace_id, user_id=member.id, role=payload.role)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This user is already a workspace member") from exc
    return _member_out(member, membership.role, membership.created_at)


@router.patch("/{organization_id}/workspaces/{workspace_id}/members/{member_id}", response_model=WorkspaceMemberOut)
def update_workspace_member(organization_id: uuid.UUID, workspace_id: uuid.UUID, member_id: uuid.UUID, payload: WorkspaceMemberRoleUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _workspace(db, user, organization_id, workspace_id, manage=True)
    membership = db.scalar(select(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.user_id == member_id))
    member = db.get(User, member_id)
    if not membership or not member:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if membership.role == "workspace_admin" and payload.role != "workspace_admin":
        admins = db.scalar(select(func.count()).select_from(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.role == "workspace_admin")) or 0
        if admins <= 1 and organization_role(db, user, organization_id) not in ORG_ADMIN_ROLES:
            raise HTTPException(status_code=409, detail="The workspace must retain at least one administrator")
    membership.role = payload.role
    db.commit()
    return _member_out(member, membership.role, membership.created_at)


@router.delete("/{organization_id}/workspaces/{workspace_id}/members/{member_id}", status_code=204)
def remove_workspace_member(organization_id: uuid.UUID, workspace_id: uuid.UUID, member_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _workspace(db, user, organization_id, workspace_id, manage=True)
    membership = db.scalar(select(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.user_id == member_id))
    if not membership:
        raise HTTPException(status_code=404, detail="Workspace member not found")
    if membership.role == "workspace_admin":
        admins = db.scalar(select(func.count()).select_from(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.role == "workspace_admin")) or 0
        if admins <= 1 and organization_role(db, user, organization_id) not in ORG_ADMIN_ROLES:
            raise HTTPException(status_code=409, detail="The workspace must retain at least one administrator")
    db.delete(membership)
    db.commit()
    return None

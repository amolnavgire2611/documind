# Author: Amol Navgire
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


OrganizationRole = Literal["org_admin", "manager", "employee", "viewer"]
WorkspaceRole = Literal["workspace_admin", "manager", "employee", "viewer"]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class OrganizationRename(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    created_at: datetime


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class DepartmentOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    created_at: datetime


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    department_id: uuid.UUID | None = None

    @field_validator("name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    department_id: uuid.UUID | None
    name: str
    role: str
    created_at: datetime


class OrganizationMemberOut(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


class OrganizationMemberRoleUpdate(BaseModel):
    role: OrganizationRole


class WorkspaceMemberCreate(BaseModel):
    email: EmailStr
    role: WorkspaceRole


class WorkspaceMemberRoleUpdate(BaseModel):
    role: WorkspaceRole


class WorkspaceMemberOut(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


class InvitationCreate(BaseModel):
    email: EmailStr
    role: OrganizationRole = "employee"
    expires_in_days: int = Field(default=7, ge=1, le=30)


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: str
    token: str
    expires_at: datetime


class InvitationAccept(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class InvitationAcceptedOut(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    role: str

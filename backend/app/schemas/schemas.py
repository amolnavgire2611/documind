# Author: Amol Navgire
import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, validator


class APIError(BaseModel):
    detail: str


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=10, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class AccountDeleteRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)


class UserSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_agent: str | None
    ip_address: str | None
    created_at: datetime
    last_accessed_at: datetime
    expires_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    type: str
    title: str
    body: str | None
    data: dict | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationReadUpdate(BaseModel):
    is_read: bool


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class Login(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    original_filename: str
    mime_type: str
    file_size: int
    status: str
    page_count: int
    title: str | None
    processing_error: str | None
    folder_id: uuid.UUID | None = None
    tags: list[str] = []
    category: str = "General"
    is_favorite: bool = False
    deleted_at: datetime | None = None
    last_accessed_at: datetime | None = None
    expires_at: datetime | None = None
    review_reminder_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DocumentPageOut(BaseModel):
    page_number: int
    text: str


class DocumentTextOut(BaseModel):
    document_id: uuid.UUID
    original_filename: str
    pages: list[DocumentPageOut]


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_ids: list[uuid.UUID] | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class CitationOut(BaseModel):
    document_id: uuid.UUID
    document_name: str
    page_numbers: list[int]
    chunk_id: uuid.UUID
    excerpt: str


class AnswerOut(BaseModel):
    answer: str
    insufficient_evidence: bool
    citations: list[CitationOut]


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    page_numbers: list[int]
    text: str
    score: float


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=200)
    workspace_id: uuid.UUID | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    title: str
    is_pinned: bool = False
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    metadata: dict | None = None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class ConversationRename(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    is_pinned: bool | None = None


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[uuid.UUID] | None = None


class UsageSummaryOut(BaseModel):
    feature: str
    total_requests: int
    tokens_input: int
    tokens_output: int
    cost_cents: int


# --- Account security ---

class LockoutStatusOut(BaseModel):
    locked: bool
    locked_until: datetime | None
    failed_attempts: int
    max_attempts: int


class EmailVerifyRequest(BaseModel):
    token: str


class EmailVerifyOut(BaseModel):
    verified: bool


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=10, max_length=128)


class PasswordResetOut(BaseModel):
    reset: bool


# --- MFA ---

class MfaSetupOut(BaseModel):
    secret: str
    provisioning_uri: str


class MfaVerifyRequest(BaseModel):
    code: str


class MfaVerifyOut(BaseModel):
    enabled: bool


class MfaDisableRequest(BaseModel):
    current_password: str


# --- Notification preferences ---

class NotificationPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    channel: str
    enabled: bool
    created_at: datetime
    updated_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    enabled: bool


# --- Retention policies ---

class RetentionPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    document_type: str
    retain_days: int
    action: str
    created_at: datetime
    updated_at: datetime


class RetentionPolicyCreate(BaseModel):
    document_type: str = Field(min_length=1, max_length=50)
    retain_days: int = Field(ge=1, le=3650)
    action: str = Field(default="trash")


class RetentionPolicyUpdate(BaseModel):
    retain_days: int | None = Field(default=None, ge=1, le=3650)
    action: str | None = Field(default=None)


# --- API keys ---


class APIKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    permissions: list[str] | None = Field(default=None, description="List of permission strings, e.g. ['documents.read', 'documents.write']")


class APIKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    key_hash: str  # shown only at creation; masked in list views
    permissions: list[str]
    expires_at: datetime | None
    created_at: datetime
    is_active: bool


class APIKeyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    permissions: list[str] | None = Field(default=None)
    is_active: bool | None = Field(default=None)


class APIKeyRevoke(BaseModel):
    revoke: bool = True


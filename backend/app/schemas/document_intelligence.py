# Author: Amol Navgire
import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class FolderOut(BaseModel):
    id: uuid.UUID
    name: str
    document_count: int = 0


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    original_filename: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = None
    is_favorite: bool | None = None
    folder_id: uuid.UUID | None = None


class DocumentAnalysisOut(BaseModel):
    analysis_type: str
    content: dict


class AIToolRequest(BaseModel):
    tool: str = Field(pattern="^(summary|compare|quiz|flashcards|extract|mindmap)$")
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=2)
    focus: str | None = Field(default=None, max_length=500)


class AIToolCitation(BaseModel):
    document_id: uuid.UUID
    document_name: str
    page_numbers: list[int]


class AIToolResponse(BaseModel):
    tool: str
    result: dict
    citations: list[AIToolCitation]
    coverage: dict


class BulkDocumentAction(BaseModel):
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)


class BulkDocumentUpdate(BulkDocumentAction):
    folder_id: uuid.UUID | None = None
    category: str | None = Field(default=None, max_length=100)
    is_favorite: bool | None = None


class DocumentClassificationOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    category: str
    subtype: str | None = None
    industry: str | None = None
    department: str | None = None
    business_function: str | None = None
    sensitivity: str
    language: str
    confidence: float
    source: str
    status: str
    evidence: dict
    corrected_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DocumentClassificationCorrection(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    subtype: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    department: str | None = Field(default=None, max_length=100)
    business_function: str | None = Field(default=None, max_length=100)
    sensitivity: str = Field(default="internal", pattern="^(public|internal|confidential|restricted)$")
    language: str = Field(default="unknown", max_length=30)


class ExtractionTemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    document_category: str = Field(min_length=1, max_length=100)
    workspace_id: uuid.UUID | None = None
    fields: list[dict] = Field(default_factory=list, max_length=200)
    validation_rules: list[dict] = Field(default_factory=list, max_length=200)
    approval_config: dict = Field(default_factory=dict)
    ai_config: dict = Field(default_factory=dict)
    is_active: bool = True


class ExtractionTemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    document_category: str
    workspace_id: uuid.UUID | None = None
    fields: list[dict]
    validation_rules: list[dict] = Field(default_factory=list)
    approval_config: dict = Field(default_factory=dict)
    ai_config: dict = Field(default_factory=dict)
    status: str = "active"
    archived_at: datetime | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DocumentExtractionOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    template_id: uuid.UUID | None = None
    status: str
    fields: dict
    source_evidence: dict
    confidence: float
    corrected_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DocumentExtractionCorrection(BaseModel):
    fields: dict


class ExtractionTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    document_category: str | None = Field(default=None, min_length=1, max_length=100)
    fields: list[dict] | None = Field(default=None, max_length=200)
    validation_rules: list[dict] | None = Field(default=None, max_length=200)
    approval_config: dict | None = None
    ai_config: dict | None = None
    is_active: bool | None = None
    status: str | None = Field(default=None, pattern="^(active|disabled|archived)$")

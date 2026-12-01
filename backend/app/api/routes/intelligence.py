# Author: Amol Navgire
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import (
    Activity,
    Document,
    DocumentClassification,
    DocumentExtraction,
    DocumentPage,
    ExtractionTemplate,
    User,
)
from app.schemas.document_intelligence import (
    DocumentClassificationCorrection,
    DocumentClassificationOut,
    DocumentExtractionCorrection,
    DocumentExtractionOut,
    ExtractionTemplateCreate,
    ExtractionTemplateOut,
    ExtractionTemplateUpdate,
)
from app.services.authorization import (
    can_access_document,
    can_access_workspace,
    document_access_condition,
)
from app.services.document_intelligence import DocumentIntelligence

router = APIRouter(prefix="/intelligence", tags=["document intelligence"])


def accessible_document(db: Session, user: User, document_id: uuid.UUID, permission: str = "document.view") -> Document:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            document_access_condition(user),
            Document.deleted_at.is_(None),
        )
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not can_access_document(db, user, document, permission):
        raise HTTPException(status_code=403, detail="Document permission denied")
    return document


def document_text(db: Session, document: Document) -> str:
    pages = db.scalars(
        select(DocumentPage)
        .where(DocumentPage.document_id == document.id)
        .order_by(DocumentPage.page_number)
    ).all()
    return "\n\n".join(page.text for page in pages)


@router.post("/documents/{document_id}/classification", response_model=DocumentClassificationOut)
def classify_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = accessible_document(db, user, document_id)
    text = document_text(db, document)
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extracted text is available for classification")

    content = DocumentIntelligence.classify(text, document.original_filename)
    record = db.scalar(select(DocumentClassification).where(DocumentClassification.document_id == document.id))
    if record:
        for field, value in content.items():
            setattr(record, field, value)
        record.corrected_by = None
        record.corrected_at = None
    else:
        record = DocumentClassification(document_id=document.id, **content)
        db.add(record)
    db.commit()
    db.refresh(record)
    db.add(Activity(
        user_id=user.id,
        action="document.classified",
        resource_type="document",
        resource_id=str(document.id),
        details={"category": record.category, "confidence": record.confidence, "source": record.source},
    ))
    db.commit()
    return record


@router.get("/documents/{document_id}/classification", response_model=DocumentClassificationOut)
def get_document_classification(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    accessible_document(db, user, document_id)
    record = db.scalar(select(DocumentClassification).where(DocumentClassification.document_id == document_id))
    if not record:
        raise HTTPException(status_code=404, detail="Document classification not found")
    return record


@router.patch("/documents/{document_id}/classification", response_model=DocumentClassificationOut)
def correct_document_classification(
    document_id: uuid.UUID,
    payload: DocumentClassificationCorrection,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    document = accessible_document(db, user, document_id, "document.update")
    record = db.scalar(select(DocumentClassification).where(DocumentClassification.document_id == document.id))
    if not record:
        raise HTTPException(status_code=404, detail="Document classification not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    record.status = "corrected"
    record.source = "human"
    record.confidence = 1.0
    record.corrected_by = user.id
    record.corrected_at = datetime.now(timezone.utc)
    db.add(Activity(
        user_id=user.id,
        action="document.classification.corrected",
        resource_type="document",
        resource_id=str(document.id),
        details=payload.model_dump(mode="json"),
    ))
    db.commit()
    db.refresh(record)
    return record


@router.get("/templates", response_model=list[ExtractionTemplateOut])
def list_extraction_templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.scalars(
        select(ExtractionTemplate)
        .where(ExtractionTemplate.owner_id == user.id, ExtractionTemplate.status != "archived")
        .order_by(ExtractionTemplate.name)
    ).all()
    # A workspace template is visible only to its workspace members.
    workspace_records = []
    from app.models.models import WorkspaceMembership
    workspace_ids = db.scalars(
        select(WorkspaceMembership.workspace_id).where(WorkspaceMembership.user_id == user.id)
    ).all()
    if workspace_ids:
        workspace_records = db.scalars(
            select(ExtractionTemplate)
            .where(ExtractionTemplate.workspace_id.in_(workspace_ids), ExtractionTemplate.status != "archived")
            .order_by(ExtractionTemplate.name)
        ).all()
    by_id = {record.id: record for record in records}
    for record in workspace_records:
        by_id.setdefault(record.id, record)
    return list(by_id.values())


@router.post("/templates", response_model=ExtractionTemplateOut, status_code=201)
def create_extraction_template(
    payload: ExtractionTemplateCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.workspace_id:
        if not can_access_workspace(db, user, payload.workspace_id, "document.update"):
            raise HTTPException(status_code=403, detail="Workspace template permission denied")
    keys: set[str] = set()
    for field in payload.fields:
        key = str(field.get("key", "")).strip()
        if not key:
            raise HTTPException(status_code=400, detail="Each extraction field requires a key")
        if key in keys:
            raise HTTPException(status_code=400, detail=f"Duplicate extraction field key: {key}")
        keys.add(key)

    record = ExtractionTemplate(
        owner_id=user.id,
        workspace_id=payload.workspace_id,
        name=payload.name.strip(),
        document_category=payload.document_category.strip(),
        fields=payload.fields,
        validation_rules=payload.validation_rules,
        approval_config=payload.approval_config,
        ai_config=payload.ai_config,
        status="active" if payload.is_active else "disabled",
        is_active=payload.is_active,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    db.add(Activity(
        user_id=user.id,
        action="extraction_template.created",
        resource_type="extraction_template",
        resource_id=str(record.id),
        details={"name": record.name, "document_category": record.document_category, "field_count": len(record.fields)},
    ))
    db.commit()
    return record


def editable_template(db: Session, user: User, template_id: uuid.UUID) -> ExtractionTemplate:
    template = db.get(ExtractionTemplate, template_id)
    if not template or template.status == "archived":
        raise HTTPException(status_code=404, detail="Extraction template not found")
    if template.workspace_id:
        if not can_access_workspace(db, user, template.workspace_id, "document.update"):
            raise HTTPException(status_code=404, detail="Extraction template not found")
    elif template.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Extraction template not found")
    return template


@router.patch("/templates/{template_id}", response_model=ExtractionTemplateOut)
def update_extraction_template(
    template_id: uuid.UUID,
    payload: ExtractionTemplateUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    template = editable_template(db, user, template_id)
    values = payload.model_dump(exclude_unset=True)
    if "name" in values:
        values["name"] = values["name"].strip()
    if "document_category" in values:
        values["document_category"] = values["document_category"].strip()
    if "fields" in values:
        keys: set[str] = set()
        for field in values["fields"]:
            key = str(field.get("key", "")).strip()
            if not key:
                raise HTTPException(status_code=400, detail="Each extraction field requires a key")
            if key in keys:
                raise HTTPException(status_code=400, detail=f"Duplicate extraction field key: {key}")
            keys.add(key)
    if "status" in values:
        template.status = values.pop("status")
        if template.status == "active":
            template.is_active = True
        elif template.status in {"disabled", "archived"}:
            template.is_active = False
    if "is_active" in values:
        template.is_active = values["is_active"]
        template.status = "active" if values["is_active"] else "disabled"
        values.pop("is_active")
    for field, value in values.items():
        setattr(template, field, value)
    db.commit()
    db.refresh(template)
    db.add(Activity(
        user_id=user.id,
        action="extraction_template.updated",
        resource_type="extraction_template",
        resource_id=str(template.id),
        details={"status": template.status, "is_active": template.is_active},
    ))
    db.commit()
    return template


@router.post("/templates/{template_id}/duplicate", response_model=ExtractionTemplateOut, status_code=201)
def duplicate_extraction_template(
    template_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    template = editable_template(db, user, template_id)
    base_name = f"{template.name} Copy"
    copy_name = base_name[:200]
    suffix = 2
    while db.scalar(
        select(ExtractionTemplate).where(
            ExtractionTemplate.owner_id == user.id,
            ExtractionTemplate.workspace_id == template.workspace_id,
            ExtractionTemplate.name == copy_name,
        )
    ):
        copy_name = f"{base_name[:190]} {suffix}"[:200]
        suffix += 1
    duplicate = ExtractionTemplate(
        owner_id=user.id,
        workspace_id=template.workspace_id,
        name=copy_name,
        document_category=template.document_category,
        fields=[dict(field) for field in template.fields],
        validation_rules=[dict(rule) for rule in template.validation_rules],
        approval_config=dict(template.approval_config),
        ai_config=dict(template.ai_config),
        status="active" if template.is_active else "disabled",
        is_active=template.is_active,
    )
    db.add(duplicate)
    db.commit()
    db.refresh(duplicate)
    return duplicate


@router.post("/templates/{template_id}/archive", response_model=ExtractionTemplateOut)
def archive_extraction_template(
    template_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    template = editable_template(db, user, template_id)
    template.status = "archived"
    template.is_active = False
    template.archived_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(template)
    db.add(Activity(
        user_id=user.id,
        action="extraction_template.archived",
        resource_type="extraction_template",
        resource_id=str(template.id),
    ))
    db.commit()
    return template


@router.post("/documents/{document_id}/extract/{template_id}", response_model=DocumentExtractionOut)
def extract_document(
    document_id: uuid.UUID,
    template_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    document = accessible_document(db, user, document_id)
    template = db.get(ExtractionTemplate, template_id)
    if not template or not template.is_active:
        raise HTTPException(status_code=404, detail="Extraction template not found")
    if template.workspace_id:
        if not can_access_workspace(db, user, template.workspace_id, "document.view"):
            raise HTTPException(status_code=404, detail="Extraction template not found")
    elif template.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Extraction template not found")

    text = document_text(db, document)
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extracted text is available for extraction")
    extracted = DocumentIntelligence.extract(text, template.fields)
    record = db.scalar(select(DocumentExtraction).where(
        DocumentExtraction.document_id == document.id,
        DocumentExtraction.template_id == template.id,
    ))
    if record:
        record.fields = extracted["fields"]
        record.source_evidence = extracted["source_evidence"]
        record.confidence = extracted["confidence"]
        record.status = "extracted"
        record.corrected_by = None
        record.corrected_at = None
    else:
        record = DocumentExtraction(
            document_id=document.id,
            template_id=template.id,
            fields=extracted["fields"],
            source_evidence=extracted["source_evidence"],
            confidence=extracted["confidence"],
        )
        db.add(record)
    db.commit()
    db.refresh(record)
    db.add(Activity(
        user_id=user.id,
        action="document.extracted",
        resource_type="document",
        resource_id=str(document.id),
        details={"template_id": str(template.id), "confidence": record.confidence},
    ))
    db.commit()
    return record


@router.get("/documents/{document_id}/extractions", response_model=list[DocumentExtractionOut])
def list_document_extractions(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    accessible_document(db, user, document_id)
    records = db.scalars(
        select(DocumentExtraction)
        .where(DocumentExtraction.document_id == document_id)
        .order_by(DocumentExtraction.created_at.desc())
    ).all()
    return records


@router.patch("/documents/{document_id}/extractions/{extraction_id}", response_model=DocumentExtractionOut)
def correct_document_extraction(
    document_id: uuid.UUID,
    extraction_id: uuid.UUID,
    payload: DocumentExtractionCorrection,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    document = accessible_document(db, user, document_id, "document.update")
    record = db.scalar(select(DocumentExtraction).where(
        DocumentExtraction.id == extraction_id,
        DocumentExtraction.document_id == document.id,
    ))
    if not record:
        raise HTTPException(status_code=404, detail="Document extraction not found")
    record.fields = payload.fields
    record.status = "corrected"
    record.confidence = 1.0
    record.corrected_by = user.id
    record.corrected_at = datetime.now(timezone.utc)
    db.add(Activity(
        user_id=user.id,
        action="document.extraction.corrected",
        resource_type="document",
        resource_id=str(document.id),
        details={"extraction_id": str(record.id), "field_count": len(payload.fields)},
    ))
    db.commit()
    db.refresh(record)
    return record

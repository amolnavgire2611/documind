# Author: Amol Navgire
import uuid
import tempfile
import zipfile
from pathlib import Path
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal, Optional
from starlette.background import BackgroundTask
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile, status, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.models import (
    Activity,
    Conversation,
    Document,
    DocumentAnalysis,
    DocumentChunk,
    DocumentFolder,
    DocumentPage,
    DocumentStatus,
    Message,
    User,
)
from app.schemas.schemas import DocumentOut, DocumentTextOut, DocumentPageOut
from app.schemas.document_intelligence import (
    FolderCreate, FolderOut, DocumentUpdate, DocumentAnalysisOut,
    BulkDocumentAction, BulkDocumentUpdate,
)
from app.services.document_service import DocumentService
from app.services.audit_service import AuditService
from app.services.authorization import can_access_document, document_access_condition, can_access_workspace, conversation_access_condition

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/limits")
def document_limits():
    settings = get_settings()
    return {
        "max_upload_size_mb": settings.max_upload_size_mb,
        "max_document_pages": settings.max_document_pages,
        "supported_types": [".pdf", ".txt", ".docx", ".xlsx", ".csv", ".pptx", ".md", ".markdown", ".html", ".htm"],
    }


def owned_document(db: Session, user: User, document_id: uuid.UUID, permission: str = "document.view") -> Document:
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


def _get_document_service(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> DocumentService:
    return DocumentService(db, user)


def _run_local_document_task(document_id: str, stored_filename: str, mime_type: str, user_id: str, job_id: str) -> None:
    """Run one Celery task in-process when only the local dev broker is absent."""
    from workers import ingest_document_task

    ingest_document_task.apply(
        args=[document_id, stored_filename, mime_type, user_id, job_id],
        throw=False,
    )


def _local_task_fallback(request: Request, background_tasks: BackgroundTasks):
    settings = get_settings()
    if getattr(request.app.state, "testing", False) or settings.app_env.lower() not in {"development", "dev"}:
        return None

    def schedule(*args: str) -> None:
        background_tasks.add_task(_run_local_document_task, *args)

    return schedule


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    workspace_id: uuid.UUID | None = Form(default=None),
    doc_service: DocumentService = Depends(_get_document_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
    content_parts: list[bytes] = []
    total_bytes = 0
    try:
        while chunk := await file.read(min(1024 * 1024, max_bytes - total_bytes + 1)):
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise HTTPException(status_code=413, detail="File exceeds the maximum upload size")
            content_parts.append(chunk)
        content = b"".join(content_parts)
        document = doc_service.upload(
            content,
            file.filename or "upload",
            file.content_type or "application/octet-stream",
            workspace_id=workspace_id,
            local_fallback=_local_task_fallback(request, background_tasks),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="Workspace upload permission required") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        await file.close()
    AuditService(db).log("document.upload", "document", str(document.id), details={
        "filename": document.original_filename,
        "size": document.file_size,
    })
    return document



@router.post("/folders", response_model=FolderOut, status_code=201)
def create_folder(payload: FolderCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = DocumentFolder(owner_id=user.id, name=payload.name.strip())
    db.add(folder); db.commit(); db.refresh(folder)
    db.add(Activity(user_id=user.id, action="create_folder", resource_type="folder", resource_id=str(folder.id), details={"name": folder.name}))
    db.commit()
    return FolderOut(id=folder.id, name=folder.name)


@router.get("/dashboard/statistics")
def dashboard_statistics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document_scope = select(Document).where(document_access_condition(user), Document.deleted_at.is_(None)).subquery()
    conversation_count = db.scalar(select(func.count()).select_from(Conversation).where(conversation_access_condition(user))) or 0
    aggregate = db.execute(
        select(
            func.count(document_scope.c.id),
            func.coalesce(func.sum(document_scope.c.file_size), 0),
            func.sum(case((document_scope.c.status == DocumentStatus.COMPLETED, 1), else_=0)),
            func.sum(case((document_scope.c.status.in_((DocumentStatus.UPLOADED, DocumentStatus.QUEUED, DocumentStatus.PROCESSING)), 1), else_=0)),
            func.sum(case((document_scope.c.status == DocumentStatus.FAILED, 1), else_=0)),
            func.sum(case((document_scope.c.is_favorite.is_(True), 1), else_=0)),
            func.coalesce(func.sum(case((document_scope.c.status == DocumentStatus.COMPLETED, document_scope.c.page_count), else_=0)), 0),
        )
    ).one()
    category_rows = db.execute(
        select(Document.category, func.count(Document.id))
        .where(document_access_condition(user), Document.deleted_at.is_(None))
        .group_by(Document.category)
    ).all()
    answered_questions = db.scalar(
        select(func.count(Message.id))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(conversation_access_condition(user), Message.role == "assistant")
    ) or 0
    return {
        "total_documents": aggregate[0] or 0,
        "storage_bytes": aggregate[1] or 0,
        "completed_documents": aggregate[2] or 0,
        "processing_documents": aggregate[3] or 0,
        "failed_documents": aggregate[4] or 0,
        "favorite_documents": aggregate[5] or 0,
        "total_pages_processed": aggregate[6] or 0,
        "conversation_count": conversation_count,
        "answered_questions": answered_questions,
        "category_counts": {category: count for category, count in category_rows},
    }


@router.get("/folders", response_model=list[FolderOut])
def list_folders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folders = db.scalars(select(DocumentFolder).where(DocumentFolder.owner_id == user.id).order_by(DocumentFolder.name)).all()
    return [
        FolderOut(
            id=folder.id,
            name=folder.name,
            document_count=db.scalar(
                select(func.count(Document.id)).where(
                    Document.folder_id == folder.id,
                    Document.deleted_at.is_(None),
                    document_access_condition(user),
                )
            ) or 0,
        )
        for folder in folders
    ]


@router.patch("/folders/{folder_id}", response_model=FolderOut)
def rename_folder(folder_id: uuid.UUID, payload: FolderCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = db.scalar(select(DocumentFolder).where(DocumentFolder.id == folder_id, DocumentFolder.owner_id == user.id))
    if not folder:
        raise HTTPException(status_code=404, detail="Collection not found")
    folder.name = payload.name.strip()
    db.add(Activity(user_id=user.id, action="rename_folder", resource_type="folder", resource_id=str(folder.id), details={"name": folder.name}))
    db.commit()
    db.refresh(folder)
    count = db.scalar(select(func.count(Document.id)).where(Document.folder_id == folder.id, Document.deleted_at.is_(None))) or 0
    return FolderOut(id=folder.id, name=folder.name, document_count=count)


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    folder = db.scalar(select(DocumentFolder).where(DocumentFolder.id == folder_id, DocumentFolder.owner_id == user.id))
    if not folder:
        raise HTTPException(status_code=404, detail="Collection not found")
    for document in db.scalars(select(Document).where(Document.folder_id == folder.id)):
        document.folder_id = None
    db.delete(folder)
    db.add(Activity(user_id=user.id, action="delete_folder", resource_type="folder", resource_id=str(folder_id), details={"name": folder.name}))
    db.commit()
    return None


@router.get("/categories", response_model=list[str])
def list_document_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(
        select(Document.category)
        .where(document_access_condition(user), Document.deleted_at.is_(None))
        .distinct()
        .order_by(Document.category)
    ).all()


@router.get("/tags", response_model=list[str])
def list_document_tags(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tag_lists = db.scalars(select(Document.tags).where(document_access_condition(user), Document.deleted_at.is_(None))).all()
    return sorted({tag for tags in tag_lists for tag in (tags or [])})


@router.get("", response_model=list[DocumentOut])
def list_documents(
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    doc_service: DocumentService = Depends(_get_document_service),
    status_filter: Optional[DocumentStatus] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    tag: Optional[str] = Query(default=None, min_length=1, max_length=100),
    search: Optional[str] = Query(default=None),
    folder_id: Optional[uuid.UUID] = Query(default=None),
    mime_type: Optional[Literal[
        "application/pdf",
        "text/plain",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]] = Query(default=None),
    created_after: Optional[date] = Query(default=None),
    created_before: Optional[date] = Query(default=None),
    sort_by: Literal["created_at", "file_size", "original_filename", "status"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    workspace_id: Optional[uuid.UUID] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if workspace_id is not None and not can_access_workspace(db, user, workspace_id):
        raise HTTPException(status_code=404, detail="Workspace not found")
    items, total = doc_service.list_documents(
        skip=(page - 1) * page_size,
        limit=page_size,
        status=status_filter,
        category=category,
        tag=tag,
        search=search,
        folder_id=folder_id,
        mime_type=mime_type,
        created_after=datetime.combine(created_after, time.min, tzinfo=timezone.utc) if created_after else None,
        created_before=datetime.combine(created_before + timedelta(days=1), time.min, tzinfo=timezone.utc) if created_before else None,
        order_by=sort_by,
        order_desc=sort_order == "desc",
        workspace_id=workspace_id,
    )
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    return items


@router.get("/trash", response_model=list[DocumentOut])
def list_trash(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    documents = db.scalars(
        select(Document)
        .where(document_access_condition(user, "document.delete"), Document.deleted_at.is_not(None))
        .order_by(Document.deleted_at.desc())
    ).all()
    return documents


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id)
    document.last_accessed_at = datetime.now(timezone.utc)
    db.commit()
    return document


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(document_id: uuid.UUID, payload: DocumentUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id, "document.update")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "folder_id" and value is not None:
            folder = db.scalar(select(DocumentFolder).where(DocumentFolder.id == value, DocumentFolder.owner_id == user.id))
            if not folder:
                raise HTTPException(status_code=404, detail="Folder not found")
        setattr(document, field, value.strip() if isinstance(value, str) else value)
    db.commit(); db.refresh(document)
    db.add(Activity(user_id=user.id, action="update_document", resource_type="document", resource_id=str(document.id), details=payload.model_dump(mode="json", exclude_unset=True)))
    db.commit()
    return document


@router.post("/{document_id}/analysis", response_model=DocumentAnalysisOut)
def analyze_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id, "ai_studio.access")
    pages = db.scalars(select(DocumentPage).where(DocumentPage.document_id == document.id).order_by(DocumentPage.page_number)).all()
    text = "\n\n".join(page.text for page in pages)
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extracted text is available for analysis")
    content = DocumentIntelligence.analyze(text)
    existing = db.scalar(select(DocumentAnalysis).where(DocumentAnalysis.document_id == document.id, DocumentAnalysis.analysis_type == "summary"))
    if existing:
        existing.content = content
    else:
        existing = DocumentAnalysis(document_id=document.id, analysis_type="summary", content=content)
        db.add(existing)
    db.commit()
    return DocumentAnalysisOut(analysis_type="summary", content=content)


@router.get("/{document_id}/analysis", response_model=list[DocumentAnalysisOut])
def get_document_analysis(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    owned_document(db, user, document_id)
    analyses = db.scalars(select(DocumentAnalysis).where(DocumentAnalysis.document_id == document_id).order_by(DocumentAnalysis.created_at.desc())).all()
    return [DocumentAnalysisOut(analysis_type=item.analysis_type, content=item.content) for item in analyses]


@router.get("/{document_id}/status", response_model=DocumentOut)
def document_status(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return owned_document(db, user, document_id)


@router.get("/{document_id}/text", response_model=DocumentTextOut)
def document_text(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id)
    pages = db.scalars(select(DocumentPage).where(DocumentPage.document_id == document.id).order_by(DocumentPage.page_number)).all()
    return DocumentTextOut(document_id=document.id, original_filename=document.original_filename, pages=[DocumentPageOut(page_number=p.page_number, text=p.text) for p in pages])


@router.get("/{document_id}/preview")
def preview_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id)
    path = Path(get_settings().upload_dir) / document.stored_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file is unavailable")
    media_type = document.mime_type if document.mime_type in ("text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document") else "application/pdf"
    return FileResponse(path, filename=document.original_filename, media_type=media_type, content_disposition_type="inline")


@router.get("/{document_id}/download")
def download_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id)
    path = Path(get_settings().upload_dir) / document.stored_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file is unavailable")
    media_type = document.mime_type if document.mime_type in ("text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document") else "application/pdf"
    return FileResponse(path, filename=document.original_filename, media_type=media_type)


@router.post("/{document_id}/retry", response_model=DocumentOut)
def retry_document(
    document_id: uuid.UUID,
    request: Request,
    background_tasks: BackgroundTasks,
    doc_service: DocumentService = Depends(_get_document_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        owned_document(db, user, document_id, "document.retry")
        document = doc_service.retry_processing(
            document_id,
            local_fallback=_local_task_fallback(request, background_tasks),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="Document retry permission required") from exc
    AuditService(db).log("document.retry", "document", str(document_id))
    return document


@router.post("/bulk/delete", status_code=200)
def bulk_delete(payload: BulkDocumentAction, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    deleted = 0
    for document_id in payload.document_ids:
        document = db.scalar(select(Document).where(Document.id == document_id, document_access_condition(user), Document.deleted_at.is_(None)))
        if not document:
            continue
        if not can_access_document(db, user, document, "document.delete"):
            continue
        document.deleted_at = datetime.now(timezone.utc)
        db.add(Activity(user_id=user.id, action="trash_document", resource_type="document", resource_id=str(document.id), details={"source": "bulk"}))
        deleted += 1
    db.commit()
    return {"deleted": deleted}


@router.post("/bulk/update", status_code=200)
def bulk_update(payload: BulkDocumentUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    updated = 0
    for document_id in payload.document_ids:
        document = db.scalar(select(Document).where(Document.id == document_id, document_access_condition(user), Document.deleted_at.is_(None)))
        if not document:
            continue
        if not can_access_document(db, user, document, "document.update"):
            continue
        if payload.folder_id is not None:
            folder = db.scalar(select(DocumentFolder).where(DocumentFolder.id == payload.folder_id, DocumentFolder.owner_id == user.id))
            if not folder:
                raise HTTPException(status_code=404, detail="Folder not found")
            document.folder_id = payload.folder_id
        if payload.category is not None:
            document.category = payload.category
        if payload.is_favorite is not None:
            document.is_favorite = payload.is_favorite
        updated += 1
    db.commit()
    return {"updated": updated}


@router.post("/bulk/download")
def bulk_download(payload: BulkDocumentAction, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    unique_ids = list(dict.fromkeys(payload.document_ids))
    if len(unique_ids) != len(payload.document_ids):
        raise HTTPException(status_code=400, detail="Choose each document only once")
    documents = db.scalars(
        select(Document).where(
            Document.id.in_(unique_ids),
            document_access_condition(user),
            Document.deleted_at.is_(None),
        )
    ).all()
    if len(documents) != len(unique_ids):
        raise HTTPException(status_code=404, detail="One or more documents were not found")
    if sum(document.file_size for document in documents) > 200 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Selected documents exceed the 200 MB bulk export limit")

    upload_root = Path(get_settings().upload_dir).resolve()
    files: list[tuple[Document, Path]] = []
    for document in documents:
        path = (upload_root / document.stored_filename).resolve()
        if path.parent != upload_root or not path.is_file():
            raise HTTPException(status_code=404, detail="A stored document is unavailable")
        files.append((document, path))

    temporary = tempfile.NamedTemporaryFile(prefix="documind-export-", suffix=".zip", delete=False)
    temporary_path = Path(temporary.name)
    temporary.close()
    try:
        with zipfile.ZipFile(temporary_path, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
            for document, path in files:
                safe_name = Path(document.original_filename).name or "document"
                archive.write(path, arcname=f"{str(document.id)[:8]}-{safe_name}")
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    return FileResponse(
        temporary_path,
        media_type="application/zip",
        filename="documind-documents.zip",
        background=BackgroundTask(temporary_path.unlink, missing_ok=True),
    )


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = owned_document(db, user, document_id, "document.delete")
    document.deleted_at = datetime.now(timezone.utc)
    db.commit()
    db.add(Activity(user_id=user.id, action="trash_document", resource_type="document", resource_id=str(document.id), details={"original_filename": document.original_filename}))
    db.commit()
    return None


@router.post("/{document_id}/restore", response_model=DocumentOut)
def restore_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = db.scalar(select(Document).where(document_access_condition(user, "document.delete"), Document.id == document_id, Document.deleted_at.is_not(None)))
    if not document:
        raise HTTPException(status_code=404, detail="Trashed document not found")
    document.deleted_at = None
    db.commit(); db.refresh(document)
    return document


@router.delete("/{document_id}/purge", status_code=204)
def purge_document(document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    document = db.scalar(select(Document).where(document_access_condition(user, "document.delete"), Document.id == document_id, Document.deleted_at.is_not(None)))
    if not document:
        raise HTTPException(status_code=404, detail="Trashed document not found")
    path = Path(get_settings().upload_dir) / document.stored_filename
    db.delete(document); db.commit()
    if path.exists():
        path.unlink()
    return None

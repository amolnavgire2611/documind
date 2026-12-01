# Author: Amol Navgire
"""Document domain service: upload, processing, retrieval, lifecycle."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.config import get_settings
from app.models.models import Document, DocumentStatus, User, DocumentFolder
from app.pdf.service import extract_document, chunk_text, validate_office_package
from app.providers.embeddings.providers import get_embedding_provider
from app.repositories.document import DocumentRepository
from app.services.background_job_service import create_job
from app.services.authorization import require_workspace_permission
from app.logging import get_logger

logger = get_logger("documents")


class DocumentService:
    """Business logic for document lifecycle with authorization boundaries."""

    def __init__(self, session: Session, user: User):
        self.session = session
        self.user = user
        self.repo = DocumentRepository(session)
        self.settings = get_settings()

    def upload(
        self,
        file_content: bytes,
        filename: str,
        mime_type: str,
        *,
        workspace_id: uuid.UUID | None = None,
        local_fallback: Callable[..., None] | None = None,
    ) -> Document:
        if workspace_id is not None:
            require_workspace_permission(self.session, self.user, workspace_id, "document.upload")
        allowed = {
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".csv": "text/csv",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            ".md": "text/markdown",
            ".markdown": "text/markdown",
            ".html": "text/html",
            ".htm": "text/html",
        }
        suffix = Path(filename or "").suffix.lower()
        if suffix not in allowed:
            raise ValueError("Supported formats are PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, and HTML")

        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(file_content) > max_bytes:
            raise ValueError("File exceeds the maximum upload size")

        if suffix == ".pdf" and file_content[:5] != b"%PDF-":
            raise ValueError("Invalid PDF file")
        if not file_content:
            raise ValueError("Document file is empty")
        office_packages = {
            ".docx": "word/document.xml",
            ".xlsx": "xl/workbook.xml",
            ".pptx": "ppt/presentation.xml",
        }
        if suffix in office_packages:
            try:
                validate_office_package(file_content, office_packages[suffix])
            except ValueError as exc:
                raise ValueError(f"Invalid {suffix[1:].upper()} document") from exc

        digest = hashlib.sha256(file_content).hexdigest()
        duplicate = self.repo.check_duplicate(self.user, digest, workspace_id)
        if duplicate:
            raise ValueError("This document has already been uploaded")

        upload_dir = Path(self.settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        stored_filename = f"{uuid.uuid4().hex}{suffix}"
        path = upload_dir / stored_filename
        path.write_bytes(file_content)

        document = self.repo.create({
            "owner_id": self.user.id,
            "workspace_id": workspace_id,
            "original_filename": Path(filename.replace(chr(92), "/")).name[:255],
            "stored_filename": stored_filename,
            "mime_type": allowed[suffix],
            "file_size": len(file_content),
            "file_sha256": digest,
            "status": DocumentStatus.QUEUED,
        })
        self.session.commit()

        job = create_job(
            session=self.session,
            user_id=self.user.id,
            task_name="document.process",
        )
        self.session.commit()

        from workers import ingest_document_task
        try:
            task = ingest_document_task.delay(
                str(document.id),
                stored_filename,
                allowed[suffix],
                str(self.user.id),
                str(job.id),
            )
        except Exception as exc:
            if local_fallback and self.settings.app_env.lower() in {"development", "dev"}:
                logger.warning("Document broker unavailable; scheduling local development processing")
                document.status = DocumentStatus.QUEUED
                document.processing_error = None
                job.status = "queued"
                job.error_message = None
                self.session.commit()
                local_fallback(
                    str(document.id),
                    stored_filename,
                    allowed[suffix],
                    str(self.user.id),
                    str(job.id),
                )
                return document
            document.status = DocumentStatus.FAILED
            document.processing_error = "The processing queue is unavailable. Retry processing shortly."
            job.status = "failed"
            job.error_message = "The processing queue is unavailable."
            self.session.commit()
            raise RuntimeError("Document was stored, but processing could not be queued") from exc
        job.celery_task_id = task.id
        job.status = "queued"
        self.session.add(job)
        self.session.commit()

        return document

    def retry_processing(
        self,
        document_id: uuid.UUID,
        *,
        local_fallback: Callable[..., None] | None = None,
    ) -> Document:
        document = self.repo.get_owned(document_id, self.user)
        if not document:
            raise ValueError("Document not found")
        if document.status not in (DocumentStatus.FAILED, DocumentStatus.CANCELLED):
            raise ValueError("Only failed or cancelled documents can be retried")

        document.status = DocumentStatus.QUEUED
        document.processing_error = None
        self.session.add(document)
        self.session.commit()

        job = create_job(
            session=self.session,
            user_id=self.user.id,
            task_name="document.process",
        )
        self.session.commit()

        from workers import ingest_document_task
        try:
            task = ingest_document_task.delay(
                str(document.id),
                document.stored_filename,
                document.mime_type,
                str(self.user.id),
                str(job.id),
            )
        except Exception as exc:
            if local_fallback and self.settings.app_env.lower() in {"development", "dev"}:
                logger.warning("Document broker unavailable; scheduling local development retry")
                document.status = DocumentStatus.QUEUED
                document.processing_error = None
                job.status = "queued"
                job.error_message = None
                self.session.commit()
                local_fallback(
                    str(document.id),
                    document.stored_filename,
                    document.mime_type,
                    str(self.user.id),
                    str(job.id),
                )
                return document
            document.status = DocumentStatus.FAILED
            document.processing_error = "The processing queue is unavailable. Retry processing shortly."
            job.status = "failed"
            job.error_message = "The processing queue is unavailable."
            self.session.commit()
            raise RuntimeError("Document processing could not be queued") from exc
        job.celery_task_id = task.id
        job.status = "queued"
        self.session.add(job)
        self.session.commit()

        return document

    def get_status(self, document_id: uuid.UUID) -> Document:
        return self.repo.get_owned(document_id, self.user)

    def list_documents(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        status: Optional[DocumentStatus] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        search: Optional[str] = None,
        folder_id: Optional[uuid.UUID] = None,
        mime_type: Optional[str] = None,
        created_after: Optional[datetime] = None,
        created_before: Optional[datetime] = None,
        order_by: str = "created_at",
        order_desc: bool = True,
        workspace_id: uuid.UUID | None = None,
    ) -> tuple[list[Document], int]:
        return self.repo.get_multi_owned(
            self.user,
            skip=skip,
            limit=limit,
            status=status,
            category=category,
            tag=tag,
            search=search,
            folder_id=folder_id,
            mime_type=mime_type,
            created_after=created_after,
            created_before=created_before,
            order_by=order_by,
            order_desc=order_desc,
            workspace_id=workspace_id,
        )

    def update_metadata(self, document_id: uuid.UUID, updates: dict) -> Document:
        document = self.repo.get_owned(document_id, self.user)
        if not document:
            raise ValueError("Document not found")
        if "folder_id" in updates and updates["folder_id"] is not None:
            folder = self.session.scalar(
                select(DocumentFolder).where(
                    DocumentFolder.id == updates["folder_id"],
                    DocumentFolder.owner_id == self.user.id,
                )
            )
            if not folder:
                raise ValueError("Folder not found")
        return self.repo.update(document, updates)

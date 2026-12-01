# Author: Amol Navgire
"""Background worker tasks for DocuMind AI.

Uses Celery with Redis as the message broker.
Tasks are idempotent and have retry policies.
"""

from celery import Celery
from app.core.config import get_settings
from app.logging import get_logger

settings = get_settings()
logger = get_logger("worker")
broker_url = settings.celery_broker_url or settings.redis_url
result_backend = settings.celery_result_backend or settings.redis_url.rsplit("/", 1)[0] + "/1"

# Celery app configuration
celery_app = Celery(
    "documind",
    broker=broker_url,
    backend=result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_time_limit=30 * 60,
    task_soft_timeout=25 * 60,
    task_acks_late=True,
    task_max_retries=3,
    retry_policy={
        "interval_start": 0,
        "interval_max": 60,
        "interval_step": 15,
    },
    worker_send_task_events=True,
    task_track_started=True,
)


def _get_db():
    from app.db.session import SessionLocal
    return SessionLocal()


@celery_app.task(bind=True, ignore_result=False)
def ingest_document_task(self, document_id: str, stored_filename: str, mime_type: str, user_id: str, job_id: str | None = None):
    """Background task to process a document ingestion pipeline."""
    from uuid import UUID
    from datetime import datetime, timezone
    from pathlib import Path
    from sqlalchemy import select
    from app.core.config import get_settings
    from app.models.models import (
        Document,
        DocumentStatus,
        DocumentPage,
        DocumentChunk,
        DocumentClassification,
        DocumentExtraction,
        ExtractionTemplate,
        Notification,
    )
    from app.pdf.service import extract_document, chunk_text
    from app.providers.embeddings.providers import get_embedding_provider
    from app.services.background_job_service import update_job
    from app.services.audit_service import AuditService
    from app.services.document_intelligence import DocumentIntelligence

    settings = get_settings()
    db = _get_db()
    try:
        document = db.scalar(
            select(Document).where(Document.id == UUID(document_id)).with_for_update()
        )
        if not document:
            raise ValueError("Document not found")
        expected_owner_id = UUID(user_id)
        if document.owner_id != expected_owner_id:
            raise ValueError("Access denied")

        if document.status in (DocumentStatus.COMPLETED, DocumentStatus.CANCELLED):
            return {"document_id": document_id, "status": document.status.value}
        if document.status not in (DocumentStatus.UPLOADED, DocumentStatus.QUEUED, DocumentStatus.PROCESSING):
            raise ValueError(f"Document cannot be processed from state {document.status}")

        document.status = DocumentStatus.PROCESSING
        document.processing_error = None
        db.commit()

        if job_id:
            update_job(db, UUID(job_id), status="running", progress=10, started_at=datetime.now(timezone.utc))

        path = Path(settings.upload_dir) / stored_filename
        if not path.exists():
            raise RuntimeError(f"File not found at {path}")

        pages, metadata, page_count = extract_document(str(path), mime_type)
        if page_count > settings.max_document_pages:
            raise ValueError(f"Document exceeds the {settings.max_document_pages}-page limit")
        document.page_count = page_count
        document.title = metadata.get("title") or document.original_filename
        document.pdf_metadata = metadata

        db.query(DocumentPage).filter(DocumentPage.document_id == document.id).delete()
        db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()

        for page in pages:
            db.add(DocumentPage(
                document_id=document.id,
                page_number=page["page_number"],
                text=page["text"],
            ))

        full_text = "\n\n".join(page["text"] for page in pages)
        if full_text.strip():
            classification = DocumentIntelligence.classify(full_text, document.original_filename)
            existing_classification = db.scalar(
                select(DocumentClassification).where(DocumentClassification.document_id == document.id)
            )
            if existing_classification:
                for field, value in classification.items():
                    setattr(existing_classification, field, value)
            else:
                db.add(DocumentClassification(document_id=document.id, **classification))

            templates = db.scalars(
                select(ExtractionTemplate).where(
                    ExtractionTemplate.is_active.is_(True),
                    ExtractionTemplate.document_category == classification["category"],
                )
            ).all()
            if document.workspace_id:
                templates = [template for template in templates if template.workspace_id == document.workspace_id]
            else:
                templates = [template for template in templates if template.workspace_id.is_(None) and template.owner_id == document.owner_id]
            for template in templates:
                extracted = DocumentIntelligence.extract(full_text, template.fields)
                existing_extraction = db.scalar(
                    select(DocumentExtraction).where(
                        DocumentExtraction.document_id == document.id,
                        DocumentExtraction.template_id == template.id,
                    )
                )
                if existing_extraction:
                    existing_extraction.fields = extracted["fields"]
                    existing_extraction.source_evidence = extracted["source_evidence"]
                    existing_extraction.confidence = extracted["confidence"]
                    existing_extraction.status = "extracted"
                else:
                    db.add(DocumentExtraction(
                        document_id=document.id,
                        template_id=template.id,
                        fields=extracted["fields"],
                        source_evidence=extracted["source_evidence"],
                        confidence=extracted["confidence"],
                    ))

        chunks = chunk_text(pages, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            raise RuntimeError("The document contains no extractable text. Scanned PDFs require OCR.")

        if job_id:
            update_job(db, UUID(job_id), status="running", progress=50)

        provider = get_embedding_provider()
        texts = [chunk["text"] for chunk in chunks]
        vectors = provider.embed(texts)
        if len(vectors) != len(chunks):
            raise RuntimeError("Embedding provider returned an incomplete batch")
        if any(len(vector) != settings.embedding_dimensions for vector in vectors):
            raise RuntimeError("Embedding provider returned an incompatible vector dimension")

        for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
            db.add(DocumentChunk(
                document_id=document.id,
                owner_id=expected_owner_id,
                chunk_index=chunk["chunk_index"],
                text=chunk["text"],
                page_numbers=chunk["page_numbers"],
                embedding=vector,
                embedding_provider=provider.name,
                embedding_model=settings.embedding_model,
                embedding_dimension=len(vector),
            ))

        document.status = DocumentStatus.COMPLETED
        document.processing_error = None
        db.add(Notification(
            user_id=expected_owner_id,
            type="document_ready",
            title="Document ready",
            body=f"{document.original_filename} finished processing and is ready to search.",
            data={"document_id": str(document.id)},
        ))
        db.commit()

        if job_id:
            update_job(db, UUID(job_id), status="completed", progress=100, result={"document_id": document_id, "status": "completed"})

        AuditService(db).log("document.processed", "document", document_id, details={"status": "completed", "pages": page_count, "chunks": len(chunks)})
        db.commit()

    except Exception as exc:
        logger.exception("Document processing failed", extra={"document_id": document_id})
        public_error = "Document processing failed. Check the file and retry."
        if isinstance(exc, ValueError) and str(exc).startswith("Document exceeds the "):
            public_error = str(exc)
        elif isinstance(exc, ValueError) and str(exc) in {
            "DOCX document content exceeds the processing limit",
            "DOCX compression ratio exceeds the processing limit",
        }:
            public_error = str(exc)
        try:
            db.rollback()
            document = db.get(Document, UUID(document_id))
            should_retry = self.request.retries < self.max_retries
            if document:
                document.status = DocumentStatus.QUEUED if should_retry else DocumentStatus.FAILED
                document.processing_error = public_error
                if not should_retry:
                    db.add(Notification(
                        user_id=expected_owner_id,
                        type="document_failed",
                        title="Document processing failed",
                        body=f"{document.original_filename} could not be processed. You can retry it from the library.",
                        data={"document_id": str(document.id)},
                    ))
                db.commit()
            if job_id:
                update_job(
                    db,
                    UUID(job_id),
                    status="queued" if should_retry else "failed",
                    error_message=public_error,
                )
                db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not persist document processing failure")
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
        raise

    finally:
        db.close()


@celery_app.task(bind=True)
def analyze_document_task(self, document_id: str, user_id: str, analysis_type: str = "summary"):
    """Background task to analyze a document."""
    from uuid import UUID
    from app.core.config import get_settings
    from app.models.models import Document, DocumentPage, DocumentAnalysis
    from app.services.document_intelligence import DocumentIntelligence
    from sqlalchemy import select

    db = _get_db()
    try:
        document = db.get(Document, UUID(document_id))
        if not document or document.owner_id != UUID(user_id):
            raise ValueError("Document not found or access denied")

        pages = db.scalars(
            select(DocumentPage).where(DocumentPage.document_id == document.id)
        ).all()

        text = "\n\n".join(page.text for page in pages)

        if not text.strip():
            return {"analysis_type": analysis_type, "content": "", "error": "No extracted text available"}

        result = DocumentIntelligence.analyze(text, analysis_type)

        existing = db.scalar(
            select(DocumentAnalysis).where(
                DocumentAnalysis.document_id == document.id,
                DocumentAnalysis.analysis_type == analysis_type,
            )
        )

        if existing:
            existing.content = result
        else:
            db.add(DocumentAnalysis(
                document_id=document.id,
                analysis_type=analysis_type,
                content=result,
            ))

        db.commit()

        return {"analysis_type": analysis_type, "content": result, "error": None}
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
    finally:
        db.close()

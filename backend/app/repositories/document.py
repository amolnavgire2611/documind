# Author: Amol Navgire
"""Document repository with user-scoped authorization."""

from datetime import datetime

from typing import Optional, Sequence
from uuid import UUID
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select, and_, or_, func

from app.repositories.base import BaseRepository
from app.models.models import Document, DocumentStatus, User, DocumentFolder
from app.services.authorization import document_access_condition


class DocumentRepository(BaseRepository[Document]):
    """Repository for Document entities with ownership enforcement."""

    def __init__(self, session: Session):
        super().__init__(session, Document)

    def get_owned(self, id: UUID, user: User) -> Optional[Document]:
        """Get a document only if it belongs to the user and is not soft-deleted."""
        stmt = (
            select(Document)
            .where(
                Document.id == id,
                document_access_condition(user),
                Document.deleted_at.is_(None),
            )
            .options(selectinload(Document.pages), selectinload(Document.chunks))
        )
        return self.session.scalar(stmt)

    def get_multi_owned(
        self,
        user: User,
        *,
        skip: int = 0,
        limit: int = 100,
        status: Optional[DocumentStatus] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        search: Optional[str] = None,
        folder_id: Optional[UUID] = None,
        mime_type: Optional[str] = None,
        created_after: Optional[datetime] = None,
        created_before: Optional[datetime] = None,
        order_by: str = "created_at",
        order_desc: bool = True,
        workspace_id: UUID | None = None,
    ) -> tuple[Sequence[Document], int]:
        """List documents owned by user with filtering and pagination. Returns (items, total)."""
        stmt = select(Document).where(
            document_access_condition(user),
            Document.deleted_at.is_(None),
        )
        count_stmt = select(func.count()).select_from(Document).where(
            document_access_condition(user),
            Document.deleted_at.is_(None),
        )

        if workspace_id is not None:
            stmt = stmt.where(Document.workspace_id == workspace_id)
            count_stmt = count_stmt.where(Document.workspace_id == workspace_id)
        if status is not None:
            stmt = stmt.where(Document.status == status)
            count_stmt = count_stmt.where(Document.status == status)
        if category is not None:
            stmt = stmt.where(Document.category == category)
            count_stmt = count_stmt.where(Document.category == category)
        if tag is not None:
            if self.session.get_bind().dialect.name == "postgresql":
                tag_filter = Document.tags.contains([tag])
            else:
                tag_values = func.json_each(Document.tags).table_valued("value").alias("document_tag")
                tag_filter = select(1).select_from(tag_values).where(tag_values.c.value == tag).correlate(Document).exists()
            stmt = stmt.where(tag_filter)
            count_stmt = count_stmt.where(tag_filter)
        if folder_id is not None:
            stmt = stmt.where(Document.folder_id == folder_id)
            count_stmt = count_stmt.where(Document.folder_id == folder_id)
        if mime_type is not None:
            stmt = stmt.where(Document.mime_type == mime_type)
            count_stmt = count_stmt.where(Document.mime_type == mime_type)
        if created_after is not None:
            stmt = stmt.where(Document.created_at >= created_after)
            count_stmt = count_stmt.where(Document.created_at >= created_after)
        if created_before is not None:
            stmt = stmt.where(Document.created_at < created_before)
            count_stmt = count_stmt.where(Document.created_at < created_before)
        if search is not None:
            search_pattern = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Document.original_filename.ilike(search_pattern),
                    Document.title.ilike(search_pattern),
                )
            )
            count_stmt = count_stmt.where(
                or_(
                    Document.original_filename.ilike(search_pattern),
                    Document.title.ilike(search_pattern),
                )
            )

        if hasattr(Document, order_by):
            column = getattr(Document, order_by)
            stmt = stmt.order_by(column.desc() if order_desc else column.asc())

        stmt = stmt.offset(skip).limit(limit)
        items = self.session.scalars(stmt).all()
        total = self.session.scalar(count_stmt) or 0
        return items, total

    def get_trashed(
        self,
        user: User,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[Sequence[Document], int]:
        """List soft-deleted documents owned by user."""
        stmt = (
            select(Document)
            .where(document_access_condition(user, "document.delete"), Document.deleted_at.is_not(None))
            .order_by(Document.deleted_at.desc())
            .offset(skip)
            .limit(limit)
        )
        count_stmt = select(func.count()).select_from(Document).where(
            document_access_condition(user, "document.delete"), Document.deleted_at.is_not(None)
        )
        items = self.session.scalars(stmt).all()
        total = self.session.scalar(count_stmt) or 0
        return items, total

    def check_duplicate(self, user: User, file_sha256: str, workspace_id: UUID | None = None) -> Optional[Document]:
        """Prevent duplicate files within the same private or shared collection."""
        stmt = select(Document).where(
            Document.owner_id == user.id,
            Document.file_sha256 == file_sha256,
            Document.workspace_id == workspace_id if workspace_id is not None else Document.workspace_id.is_(None),
            Document.deleted_at.is_(None),
        )
        return self.session.scalar(stmt)

    def create(self, obj_in: dict) -> Document:
        doc = Document(**obj_in)
        self.session.add(doc)
        self.session.flush()
        return doc

    def soft_delete(self, id: UUID, user: User) -> bool:
        doc = self.get_owned(id, user)
        if doc:
            from datetime import datetime, timezone
            doc.deleted_at = datetime.now(timezone.utc)
            self.session.add(doc)
            self.session.flush()
            return True
        return False

    def restore(self, id: UUID, user: User) -> Optional[Document]:
        doc = self.session.scalar(
            select(Document).where(
                Document.id == id,
                document_access_condition(user, "document.delete"),
                Document.deleted_at.is_not(None),
            )
        )
        if doc:
            doc.deleted_at = None
            self.session.add(doc)
            self.session.flush()
        return doc

    def purge(self, id: UUID, user: User) -> bool:
        doc = self.session.scalar(
            select(Document).where(
                Document.id == id,
                document_access_condition(user, "document.delete"),
                Document.deleted_at.is_not(None),
            )
        )
        if doc:
            self.session.delete(doc)
            self.session.flush()
            return True
        return False

# Author: Amol Navgire
"""Base repository with common CRUD operations."""

from typing import TypeVar, Generic, Sequence, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select, func, delete
from app.db.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Base repository providing generic CRUD operations."""

    def __init__(self, session: Session, model: type[ModelType]):
        self.session = session
        self.model = model

    def get(self, id: UUID) -> Optional[ModelType]:
        return self.session.get(self.model, id)

    def get_multi(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        order_by: str = "created_at",
        order_desc: bool = True,
    ) -> Sequence[ModelType]:
        stmt = select(self.model)
        if hasattr(self.model, order_by):
            column = getattr(self.model, order_by)
            stmt = stmt.order_by(column.desc() if order_desc else column.asc())
        stmt = stmt.offset(skip).limit(limit)
        return self.session.scalars(stmt).all()

    def count(self, **filters) -> int:
        stmt = select(func.count()).select_from(self.model)
        for key, value in filters.items():
            if hasattr(self.model, key):
                stmt = stmt.where(getattr(self.model, key) == value)
        return self.session.scalar(stmt) or 0

    def create(self, obj_in: dict) -> ModelType:
        obj = self.model(**obj_in)
        self.session.add(obj)
        self.session.flush()
        return obj

    def update(self, db_obj: ModelType, obj_in: dict) -> ModelType:
        for field, value in obj_in.items():
            if hasattr(db_obj, field):
                setattr(db_obj, field, value)
        self.session.add(db_obj)
        self.session.flush()
        return db_obj

    def delete(self, id: UUID) -> bool:
        obj = self.get(id)
        if obj:
            self.session.delete(obj)
            self.session.flush()
            return True
        return False

    def exists(self, id: UUID) -> bool:
        return self.session.query(self.model).filter(self.model.id == id).first() is not None
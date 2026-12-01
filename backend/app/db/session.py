# Author: Amol Navgire
from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(
    settings.database_url, 
    pool_pre_ping=True, 
    connect_args=connect_args,
    poolclass=NullPool if not settings.database_url.startswith("sqlite") else None
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_db_readonly() -> Generator[Session, None, None]:
    """Readonly session for operations that don't modify data."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

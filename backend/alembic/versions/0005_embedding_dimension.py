# Author: Amol Navgire
"""Align pgvector column dimensions with the configured embedding provider.

Revision ID: 0005_embedding_dimension
Revises: 0004_merge_document_intelligence_heads
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from app.core.config import get_settings

revision = "0005_embedding_dimension"
down_revision = "0004_merge_document_intelligence_heads"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return

    dimension = get_settings().embedding_dimensions
    if dimension == 384:
        return

    existing_vectors = connection.scalar(
        sa.text("SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL")
    )
    if existing_vectors:
        raise RuntimeError(
            "Changing EMBEDDING_DIMENSIONS requires re-embedding existing documents first"
        )
    op.alter_column(
        "document_chunks",
        "embedding",
        existing_type=Vector(384),
        type_=Vector(dimension),
        postgresql_using=f"embedding::vector({dimension})",
    )


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    dimension = get_settings().embedding_dimensions
    if dimension == 384:
        return
    existing_vectors = connection.scalar(
        sa.text("SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL")
    )
    if existing_vectors:
        raise RuntimeError("Cannot downgrade vector dimensions while embeddings are present")
    op.alter_column(
        "document_chunks",
        "embedding",
        existing_type=Vector(dimension),
        type_=Vector(384),
        postgresql_using="embedding::vector(384)",
    )

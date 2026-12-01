# Author: Amol Navgire
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import inspect

revision = "0002_advanced_document_intelligence"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def _document_intelligence_schema_is_complete(bind):
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())
    required_tables = {
        "document_folders",
        "document_versions",
        "document_analyses",
        "activities",
    }
    if not required_tables.issubset(tables):
        return False
    document_columns = {column["name"] for column in inspector.get_columns("documents")}
    conversation_columns = {column["name"] for column in inspector.get_columns("conversations")}
    return {
        "folder_id", "tags", "category", "is_favorite", "deleted_at", "last_accessed_at"
    }.issubset(document_columns) and "is_pinned" in conversation_columns


def upgrade():
    # 0002_document_intelligence is an older equivalent revision ID found in
    # some checkouts. When Alembic walks both branches, only the first branch
    # should create these objects.
    existing_tables = set(inspect(op.get_bind()).get_table_names())
    if "document_folders" in existing_tables:
        if not _document_intelligence_schema_is_complete(op.get_bind()):
            raise RuntimeError("Existing document-intelligence schema is incomplete; repair it before migrating")
        return
    op.create_table("document_folders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"))
    op.create_index("ix_document_folders_owner_id", "document_folders", ["owner_id"])

    with op.batch_alter_table("documents") as batch_op:
        batch_op.add_column(sa.Column("folder_id", postgresql.UUID(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("tags", postgresql.JSONB(), nullable=False, server_default="[]"))
        batch_op.add_column(sa.Column("category", sa.String(100), nullable=False, server_default="General"))
        batch_op.add_column(sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_documents_folder_id", ["folder_id"])
        batch_op.create_foreign_key("fk_documents_folder_id", "document_folders", ["folder_id"], ["id"], ondelete="SET NULL")

    op.create_table("document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("stored_filename", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_document_version"))
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"])

    op.create_table("document_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("analysis_type", sa.String(50), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("document_id", "analysis_type", name="uq_document_analysis_type"))
    op.create_index("ix_document_analyses_document_id", "document_analyses", ["document_id"])

    op.create_table("activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=False),
        sa.Column("details", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"))
    op.create_index("ix_activities_user_id", "activities", ["user_id"])

    op.add_column("conversations", sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("conversations", "is_pinned")
    op.drop_table("activities")
    op.drop_table("document_analyses")
    op.drop_table("document_versions")
    with op.batch_alter_table("documents") as batch_op:
        batch_op.drop_constraint("fk_documents_folder_id", type_="foreignkey")
        batch_op.drop_index("ix_documents_folder_id")
        batch_op.drop_column("last_accessed_at")
        batch_op.drop_column("deleted_at")
        batch_op.drop_column("is_favorite")
        batch_op.drop_column("category")
        batch_op.drop_column("tags")
        batch_op.drop_column("folder_id")
    op.drop_table("document_folders")

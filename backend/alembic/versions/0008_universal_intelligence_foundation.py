# Author: Amol Navgire
"""Add configurable document classification and extraction foundation.

Revision ID: 0008_universal_intelligence_foundation
Revises: 0007_security_quotas_retention
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_universal_intelligence_foundation"
down_revision = "0007_security_quotas_retention"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "document_classifications",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", sa.UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("subtype", sa.String(100), nullable=True),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("department", sa.String(100), nullable=True),
        sa.Column("business_function", sa.String(100), nullable=True),
        sa.Column("sensitivity", sa.String(30), nullable=False),
        sa.Column("language", sa.String(30), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("corrected_by", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["corrected_by"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("document_id", name="uq_document_classification_document"),
    )
    op.create_index("ix_document_classifications_document_id", "document_classifications", ["document_id"])

    op.create_table(
        "extraction_templates",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", sa.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("document_category", sa.String(100), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("owner_id", "workspace_id", "name", name="uq_extraction_template_scope_name"),
    )
    op.create_index("ix_extraction_templates_owner_id", "extraction_templates", ["owner_id"])
    op.create_index("ix_extraction_templates_workspace_id", "extraction_templates", ["workspace_id"])

    op.create_table(
        "document_extractions",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True),
        sa.Column("document_id", sa.UUID(as_uuid=True), nullable=False),
        sa.Column("template_id", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("source_evidence", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("corrected_by", sa.UUID(as_uuid=True), nullable=True),
        sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_id"], ["extraction_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["corrected_by"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("document_id", "template_id", name="uq_document_template_extraction"),
    )
    op.create_index("ix_document_extractions_document_id", "document_extractions", ["document_id"])
    op.create_index("ix_document_extractions_template_id", "document_extractions", ["template_id"])


def downgrade():
    op.drop_index("ix_document_extractions_template_id", table_name="document_extractions")
    op.drop_index("ix_document_extractions_document_id", table_name="document_extractions")
    op.drop_table("document_extractions")
    op.drop_index("ix_extraction_templates_workspace_id", table_name="extraction_templates")
    op.drop_index("ix_extraction_templates_owner_id", table_name="extraction_templates")
    op.drop_table("extraction_templates")
    op.drop_index("ix_document_classifications_document_id", table_name="document_classifications")
    op.drop_table("document_classifications")

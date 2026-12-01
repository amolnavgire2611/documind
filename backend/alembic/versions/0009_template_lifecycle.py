# Author: Amol Navgire
"""Add extraction template lifecycle and automation configuration.

Revision ID: 0009_template_lifecycle
Revises: 0008_universal_intelligence_foundation
"""

from alembic import op
import sqlalchemy as sa


revision = "0009_template_lifecycle"
down_revision = "0008_universal_intelligence_foundation"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("extraction_templates") as batch_op:
        batch_op.add_column(sa.Column("validation_rules", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
        batch_op.add_column(sa.Column("approval_config", sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
        batch_op.add_column(sa.Column("ai_config", sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
        batch_op.add_column(sa.Column("status", sa.String(30), nullable=False, server_default="active"))
        batch_op.add_column(sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    with op.batch_alter_table("extraction_templates") as batch_op:
        batch_op.drop_column("archived_at")
        batch_op.drop_column("status")
        batch_op.drop_column("ai_config")
        batch_op.drop_column("approval_config")
        batch_op.drop_column("validation_rules")

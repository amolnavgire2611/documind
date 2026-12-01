# Author: Amol Navgire
"""Add expires_at and review_reminder_at columns to documents table.

Revision ID: 0010_add_document_expiry
Revises: 0009_template_lifecycle
"""

from alembic import op
import sqlalchemy as sa


revision = "0010_add_document_expiry"
down_revision = "0009_template_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("documents") as batch_op:
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("review_reminder_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    with op.batch_alter_table("documents") as batch_op:
        batch_op.drop_column("review_reminder_at")
        batch_op.drop_column("expires_at")

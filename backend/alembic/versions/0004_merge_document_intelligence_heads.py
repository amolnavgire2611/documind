# Author: Amol Navgire
"""Merge the two historical document-intelligence migration branches.

Revision ID: 0004_merge_document_intelligence_heads
Revises: 0003_enterprise_entities, 0002_document_intelligence
"""

revision = "0004_merge_document_intelligence_heads"
down_revision = ("0003_enterprise_entities", "0002_document_intelligence")
branch_labels = None
depends_on = None


def upgrade():
    # This revision only joins migration history; both branches contain the
    # document-intelligence schema (with guards against duplicate DDL).
    pass


def downgrade():
    # Schema downgrade is handled by the individual parent revisions.
    pass

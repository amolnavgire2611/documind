# Author: Amol Navgire
#!/usr/bin/env python3
"""Delete only the named disposable UAT organization and account."""

from __future__ import annotations

import secrets
import sys

from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models.models import (
    Department,
    DocumentFolder,
    ExtractionTemplate,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.services.auth_service import AuthService


def main() -> None:
    if len(sys.argv) not in (3, 4):
        raise SystemExit("Usage: cleanup-uat-account.py <exact-email> <exact-organization-name> [--organization-only]")

    email = sys.argv[1]
    organization_name = sys.argv[2]
    organization_only = len(sys.argv) == 4 and sys.argv[3] == "--organization-only"
    uat_tag = organization_name.removeprefix("UAT Organization ")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            db.execute(
                delete(DocumentFolder).where(
                    DocumentFolder.name == f"UAT Collection {uat_tag}"
                )
            )
            db.execute(
                delete(ExtractionTemplate).where(
                    ExtractionTemplate.name.like(f"UAT Invoice {uat_tag}%")
                )
            )
            db.commit()
            print("Account is already absent; named UAT-owned artifacts were cleaned.")
            return

        organization = db.scalar(
            select(Organization).where(
                Organization.name == organization_name,
                Organization.created_by == user.id,
            )
        )
        if organization:
            workspace_ids = list(
                db.scalars(
                    select(Workspace.id).where(
                        Workspace.organization_id == organization.id,
                        Workspace.created_by == user.id,
                    )
                )
            )
            if workspace_ids:
                db.execute(
                    delete(ExtractionTemplate).where(
                        ExtractionTemplate.workspace_id.in_(workspace_ids)
                    )
                )
                db.execute(
                    delete(WorkspaceMembership).where(
                        WorkspaceMembership.workspace_id.in_(workspace_ids)
                    )
                )
                db.execute(
                    delete(Workspace).where(
                        Workspace.id.in_(workspace_ids),
                        Workspace.created_by == user.id,
                    )
                )
            db.execute(
                delete(OrganizationInvitation).where(
                    OrganizationInvitation.organization_id == organization.id
                )
            )
            db.execute(
                delete(Department).where(Department.organization_id == organization.id)
            )
            db.execute(
                delete(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization.id
                )
            )
            db.delete(organization)
            db.commit()
        else:
            db.commit()

        if organization_only:
            print("Named disposable UAT organization and workspace were removed.")
            return

        db.execute(delete(DocumentFolder).where(DocumentFolder.owner_id == user.id))
        db.execute(delete(ExtractionTemplate).where(ExtractionTemplate.owner_id == user.id))
        auth = AuthService(db)
        temporary_password = secrets.token_urlsafe(32)
        user.password_hash = auth.hash_password(temporary_password)
        db.commit()
        auth.delete_account(user, temporary_password)

    print("Named disposable UAT account and its private documents were deleted.")


if __name__ == "__main__":
    main()

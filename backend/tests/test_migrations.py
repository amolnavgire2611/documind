# Author: Amol Navgire
import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path


def _run_alembic(backend_dir: Path, database_path: Path, revision: str) -> None:
    environment = os.environ.copy()
    environment["APP_ENV"] = "development"
    environment["DATABASE_URL"] = f"sqlite:///{database_path}"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", revision],
        cwd=backend_dir,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Alembic upgrade failed:\n{result.stdout}\n{result.stderr}"


def test_sqlite_migrations_upgrade_without_losing_existing_documents(tmp_path):
    backend_dir = Path(__file__).resolve().parents[1]
    database_path = tmp_path / "migration-preservation.sqlite"
    user_id = uuid.uuid4().hex
    document_id = uuid.uuid4().hex

    _run_alembic(backend_dir, database_path, "0001_initial")
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "insert into users (id,email,full_name,password_hash,is_active,created_at,updated_at) values (?,?,?,?,?,?,?)",
            (user_id, "migration-check@example.com", "Migration Check", "hash", 1, "2026-01-01", "2026-01-01"),
        )
        connection.execute(
            "insert into documents (id,owner_id,original_filename,stored_filename,mime_type,file_size,file_sha256,status,page_count,title,pdf_metadata,processing_error,created_at,updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (document_id, user_id, "legacy.pdf", "legacy-upload.pdf", "application/pdf", 1, "f" * 64, "FAILED", 0, None, "{}", "previous failure", "2026-01-01", "2026-01-01"),
        )

    _run_alembic(backend_dir, database_path, "head")
    with sqlite3.connect(database_path) as connection:
        document = connection.execute(
            "select original_filename, stored_filename, owner_id, tags, category from documents where id = ?",
            (document_id,),
        ).fetchone()
        user_count = connection.execute("select count(*) from users where id = ?", (user_id,)).fetchone()[0]
        workspace_id = connection.execute("select workspace_id from documents where id = ?", (document_id,)).fetchone()[0]
        tenant_tables = {row[0] for row in connection.execute("select name from sqlite_master where type = 'table'").fetchall()}
        revision = connection.execute("select version_num from alembic_version").fetchall()

    assert document == ("legacy.pdf", "legacy-upload.pdf", user_id, "[]", "General")
    assert user_count == 1
    assert workspace_id is None
    assert {"organizations", "organization_memberships", "departments", "workspaces", "workspace_memberships", "organization_invitations"}.issubset(tenant_tables)
    assert {"document_classifications", "extraction_templates", "document_extractions"}.issubset(tenant_tables)
    assert revision == [("0009_template_lifecycle",)]

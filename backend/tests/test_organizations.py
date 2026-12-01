# Author: Amol Navgire
import hashlib
import uuid
from pathlib import Path

from sqlalchemy import select

from app.models.models import Conversation, Document, DocumentChunk, DocumentPage, DocumentStatus, Message, OrganizationInvitation


def _account(client, email, name):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "long-password-123"},
    )
    assert response.status_code == 201
    tokens = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "long-password-123"}
    )
    assert tokens.status_code == 200
    return {"Authorization": f"Bearer {tokens.json()['access_token']}"}


def test_organization_invites_and_workspace_content_are_tenant_scoped(client, db_session):
    admin_headers = _account(client, "tenant-admin@example.com", "Tenant Admin")
    member_headers = _account(client, "tenant-member@example.com", "Tenant Member")
    outsider_headers = _account(client, "tenant-outsider@example.com", "Tenant Outsider")

    created_org = client.post(
        "/api/v1/organizations", headers=admin_headers, json={"name": "Research"}
    )
    assert created_org.status_code == 201
    organization_id = created_org.json()["id"]
    assert created_org.json()["role"] == "org_admin"
    assert client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=admin_headers,
        json={"current_password": "long-password-123"},
    ).status_code == 400
    admin_id = client.get("/api/v1/auth/me", headers=admin_headers).json()["id"]
    assert client.delete(
        f"/api/v1/organizations/{organization_id}/members/{admin_id}",
        headers=admin_headers,
    ).status_code == 409

    invitation = client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        headers=admin_headers,
        json={"email": "tenant-member@example.com", "role": "employee"},
    )
    assert invitation.status_code == 201
    raw_token = invitation.json()["token"]
    assert len(raw_token) >= 40
    revoked = client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        headers=admin_headers,
        json={"email": "pending-invite@example.com", "role": "viewer"},
    ).json()
    assert client.delete(
        f"/api/v1/organizations/{organization_id}/invitations/{revoked['id']}",
        headers=admin_headers,
    ).status_code == 204
    assert client.post(
        "/api/v1/organizations/invitations/accept",
        headers=member_headers,
        json={"token": revoked["token"]},
    ).status_code == 404

    assert client.get("/api/v1/organizations", headers=member_headers).json() == []
    assert client.post(
        "/api/v1/organizations/invitations/accept",
        headers=outsider_headers,
        json={"token": raw_token},
    ).status_code == 403
    accepted = client.post(
        "/api/v1/organizations/invitations/accept",
        headers=member_headers,
        json={"token": raw_token},
    )
    assert accepted.status_code == 200
    assert accepted.json()["role"] == "employee"
    assert client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        headers=member_headers,
        json={"email": "new-user@example.com", "role": "employee"},
    ).status_code == 403
    assert client.post(
        "/api/v1/organizations/invitations/accept",
        headers=member_headers,
        json={"token": raw_token},
    ).status_code == 404

    department = client.post(
        f"/api/v1/organizations/{organization_id}/departments",
        headers=admin_headers,
        json={"name": "Research"},
    )
    assert department.status_code == 201
    workspace_response = client.post(
        f"/api/v1/organizations/{organization_id}/workspaces",
        headers=admin_headers,
        json={"name": "Shared Library", "department_id": department.json()["id"]},
    )
    assert workspace_response.status_code == 201
    workspace_id = workspace_response.json()["id"]

    added = client.post(
        f"/api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members",
        headers=admin_headers,
        json={"email": "tenant-member@example.com", "role": "viewer"},
    )
    assert added.status_code == 201
    assert client.get(
        f"/api/v1/organizations/{organization_id}/workspaces", headers=member_headers
    ).json()[0]["id"] == workspace_id
    assert client.get(
        f"/api/v1/organizations/{organization_id}/workspaces", headers=outsider_headers
    ).status_code == 404

    assert client.post(
        "/api/v1/documents",
        headers=member_headers,
        data={"workspace_id": workspace_id},
        files={"file": ("viewer-upload.txt", b"This viewer cannot upload.", "text/plain")},
    ).status_code == 403
    shared_chat = client.post(
        "/api/v1/conversations",
        headers=member_headers,
        json={"title": "Shared chat", "workspace_id": workspace_id},
    )
    assert shared_chat.status_code == 201
    assert shared_chat.json()["workspace_id"] == workspace_id

    shared_document = Document(
        owner_id=uuid.UUID(client.get("/api/v1/auth/me", headers=admin_headers).json()["id"]),
        workspace_id=uuid.UUID(workspace_id),
        original_filename="shared-policy.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_size=48,
        file_sha256=uuid.uuid4().hex + "a" * 32,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    private_document = Document(
        owner_id=shared_document.owner_id,
        original_filename="private-policy.pdf",
        stored_filename=f"{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_size=48,
        file_sha256=uuid.uuid4().hex + "b" * 32,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    db_session.add_all([shared_document, private_document])
    db_session.flush()
    db_session.add(DocumentPage(document_id=shared_document.id, page_number=1, text="Shared policy evidence."))
    conversation = Conversation(owner_id=shared_document.owner_id, workspace_id=uuid.UUID(workspace_id), title="Shared questions")
    db_session.add(conversation)
    db_session.flush()
    db_session.add(Message(conversation_id=conversation.id, role="assistant", content="Shared answer."))
    db_session.commit()

    member_documents = client.get("/api/v1/documents", headers=member_headers)
    assert member_documents.status_code == 200
    assert [row["id"] for row in member_documents.json()] == [str(shared_document.id)]
    assert client.get(
        f"/api/v1/documents/{shared_document.id}/text", headers=member_headers
    ).json()["pages"][0]["text"] == "Shared policy evidence."
    assert client.get(
        f"/api/v1/documents/{private_document.id}", headers=member_headers
    ).status_code == 404
    assert client.get(
        f"/api/v1/documents/{shared_document.id}", headers=outsider_headers
    ).status_code == 404
    assert client.delete(
        f"/api/v1/documents/{shared_document.id}", headers=member_headers
    ).status_code == 403
    assert client.post(
        "/api/v1/ai/tools",
        headers=member_headers,
        json={"tool": "summary", "document_ids": [str(shared_document.id)]},
    ).status_code == 403

    member_conversation = client.get(
        f"/api/v1/conversations/{conversation.id}", headers=member_headers
    )
    assert member_conversation.status_code == 200
    assert member_conversation.json()["messages"][0]["content"] == "Shared answer."
    assert client.get(
        f"/api/v1/conversations/{conversation.id}", headers=outsider_headers
    ).status_code == 404

    promoted = client.patch(
        f"/api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members/{client.get('/api/v1/auth/me', headers=member_headers).json()['id']}",
        headers=admin_headers,
        json={"role": "manager"},
    )
    assert promoted.status_code == 200
    assert client.delete(
        f"/api/v1/documents/{shared_document.id}", headers=member_headers
    ).status_code == 204

    member_id = client.get("/api/v1/auth/me", headers=member_headers).json()["id"]
    assert client.delete(
        f"/api/v1/organizations/{organization_id}/members/{member_id}",
        headers=admin_headers,
    ).status_code == 204
    assert client.get(
        f"/api/v1/organizations/{organization_id}/workspaces", headers=member_headers
    ).status_code == 404
    assert client.get(
        f"/api/v1/conversations/{shared_chat.json()['id']}", headers=member_headers
    ).status_code == 404

    invitation_row = db_session.scalar(select(OrganizationInvitation))
    assert invitation_row.token_hash == hashlib.sha256(raw_token.encode()).hexdigest()


def test_account_deletion_transfers_workspace_content_to_org_admin(client, db_session, tmp_path, monkeypatch):
    admin_headers = _account(client, "handoff-admin@example.com", "Handoff Admin")
    member_headers = _account(client, "handoff-member@example.com", "Handoff Member")
    admin_id = uuid.UUID(client.get("/api/v1/auth/me", headers=admin_headers).json()["id"])
    member = client.get("/api/v1/auth/me", headers=member_headers).json()
    member_id = uuid.UUID(member["id"])

    organization = client.post("/api/v1/organizations", headers=admin_headers, json={"name": "Handoff"}).json()
    invitation = client.post(
        f"/api/v1/organizations/{organization['id']}/invitations",
        headers=admin_headers,
        json={"email": member["email"], "role": "employee"},
    ).json()
    assert client.post("/api/v1/organizations/invitations/accept", headers=member_headers, json={"token": invitation["token"]}).status_code == 200
    workspace = client.post(
        f"/api/v1/organizations/{organization['id']}/workspaces",
        headers=admin_headers,
        json={"name": "Handoff workspace"},
    ).json()
    assert client.post(
        f"/api/v1/organizations/{organization['id']}/workspaces/{workspace['id']}/members",
        headers=admin_headers,
        json={"email": member["email"], "role": "employee"},
    ).status_code == 201

    stored_filename = f"{uuid.uuid4().hex}.pdf"
    stored_path = Path(tmp_path) / stored_filename
    stored_path.write_bytes(b"shared file bytes")
    document = Document(
        owner_id=member_id,
        workspace_id=uuid.UUID(workspace["id"]),
        original_filename="shared.pdf",
        stored_filename=stored_filename,
        mime_type="application/pdf",
        file_size=18,
        file_sha256=uuid.uuid4().hex + "c" * 32,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(DocumentChunk(document_id=document.id, owner_id=member_id, chunk_index=0, text="Shared workspace data", page_numbers=[1]))
    conversation = Conversation(owner_id=member_id, workspace_id=uuid.UUID(workspace["id"]), title="Member conversation")
    db_session.add(conversation)
    db_session.commit()

    import app.core.config as config

    monkeypatch.setattr(config, "get_settings", lambda: type("Settings", (), {"upload_dir": str(tmp_path)})())
    deleted = client.request(
        "DELETE",
        "/api/v1/auth/me",
        headers=member_headers,
        json={"current_password": "long-password-123"},
    )
    assert deleted.status_code == 204
    assert stored_path.exists()
    db_session.expire_all()
    assert db_session.get(Document, document.id).owner_id == admin_id
    assert db_session.scalar(select(DocumentChunk).where(DocumentChunk.document_id == document.id)).owner_id == admin_id
    assert db_session.get(Conversation, conversation.id).owner_id == admin_id
    assert client.get(f"/api/v1/documents/{document.id}", headers=admin_headers).status_code == 200


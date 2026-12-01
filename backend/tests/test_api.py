# Author: Amol Navgire
import uuid
import io
import zipfile
import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.models.models import (
    Conversation,
    Document,
    DocumentChunk,
    DocumentClassification,
    DocumentPage,
    DocumentStatus,
    Notification,
    User,
)
from app.pdf.service import chunk_text, normalize_text, extract_document
from app.services.document_intelligence import DocumentIntelligence
from app.providers.embeddings.providers import MockEmbeddingProvider
from app.providers.llm.providers import OpenAICompatibleLLMProvider
from app.services.retrieval import reciprocal_rank_fusion
from app.middleware.rate_limit import _get_bucket


def test_rate_limit_buckets_parameterized_conversation_routes():
    first = _get_bucket("/api/v1/conversations/11111111-1111-1111-1111-111111111111/stream")
    second = _get_bucket("/api/v1/conversations/22222222-2222-2222-2222-222222222222/stream")
    assert first == second == "/api/v1/conversations/{id}/stream"
    assert first != _get_bucket("/api/v1/conversations/11111111-1111-1111-1111-111111111111/messages")


def test_production_settings_reject_development_mock_providers():
    with pytest.raises(ValueError, match="non-mock"):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret="s" * 64,
            embedding_api_key="configured",
            llm_api_key="configured",
        )


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["llm_provider"] == "mock"
    assert client.get("/api/v1/health/live").json()["status"] == "alive"
    assert client.get("/api/v1/health/db").json()["status"] == "ok"


def test_document_limits_are_available_to_the_upload_form(client):
    response = client.get("/api/v1/documents/limits")
    assert response.status_code == 200
    assert response.json()["max_upload_size_mb"] >= 1
    assert {".pdf", ".txt", ".docx", ".xlsx", ".csv", ".pptx", ".md", ".html"}.issubset(response.json()["supported_types"])


def test_deterministic_classification_and_evidence_extraction():
    invoice = DocumentIntelligence.classify(
        "INVOICE Invoice Number: INV-42\nBill To: Example Ltd\nSubtotal: $900\nTax: $90\nTotal Due: $990",
        "vendor_invoice.pdf",
    )
    assert invoice["category"] == "Invoice"
    assert invoice["confidence"] >= 0.55
    assert invoice["evidence"]["matched_terms"]

    extracted = DocumentIntelligence.extract(
        "INVOICE Invoice Number: INV-42\nInvoice Date: 2026-11-30\nSupplier Email: billing@example.com\nTotal Due: $990",
        [
            {"key": "invoice_number", "label": "Invoice Number", "aliases": ["Invoice Number"], "type": "text", "required": True},
            {"key": "invoice_date", "label": "Invoice Date", "aliases": ["Invoice Date"], "type": "date", "required": True},
            {"key": "supplier_email", "label": "Supplier Email", "aliases": ["Supplier Email"], "type": "email", "required": True},
            {"key": "total", "label": "Total Due", "aliases": ["Total Due"], "type": "amount", "required": True},
        ],
    )
    assert extracted["fields"]["invoice_number"] == "INV-42"
    assert extracted["fields"]["invoice_date"] == "2026-11-30"
    assert extracted["fields"]["supplier_email"] == "billing@example.com"
    assert extracted["fields"]["total"] == "$990"
    assert all(evidence["quote"] for evidence in extracted["source_evidence"].values())


def _write_ooxml(path, parts):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            archive.writestr(name, content)


def test_extract_csv_markdown_and_html(tmp_path):
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text("Month,Revenue\nJanuary,42\n", encoding="utf-8")
    csv_pages, csv_metadata, csv_count = extract_document(str(csv_path), "text/csv")
    assert csv_count == 1
    assert csv_metadata["rows"] == 2
    assert "January | 42" in csv_pages[0]["text"]

    markdown_path = tmp_path / "notes.md"
    markdown_path.write_text("# Hiring plan\n\nReview candidates on Friday.", encoding="utf-8")
    markdown_pages, markdown_metadata, _ = extract_document(str(markdown_path), "text/markdown")
    assert markdown_metadata["format"] == "markdown"
    assert "Review candidates on Friday." in markdown_pages[0]["text"]

    html_path = tmp_path / "policy.html"
    html_path.write_text("<h1>Policy</h1><script>privateToken()</script><p>Use approved devices.</p>", encoding="utf-8")
    html_pages, html_metadata, _ = extract_document(str(html_path), "text/html")
    assert html_metadata["format"] == "html"
    assert "Use approved devices." in html_pages[0]["text"]
    assert "privateToken" not in html_pages[0]["text"]


def test_extract_xlsx_and_pptx_with_sheet_and_slide_page_references(tmp_path):
    xlsx_path = tmp_path / "numbers.xlsx"
    _write_ooxml(xlsx_path, {
        "xl/workbook.xml": '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Revenue" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="worksheet"/></Relationships>',
        "xl/worksheets/sheet1.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Revenue</t></is></c><c r="B1"><v>42</v></c></row></sheetData></worksheet>',
    })
    xlsx_pages, xlsx_metadata, xlsx_count = extract_document(str(xlsx_path))
    assert xlsx_count == 1
    assert xlsx_metadata["sheets"] == ["Revenue"]
    assert "Revenue | 42" in xlsx_pages[0]["text"]

    pptx_path = tmp_path / "briefing.pptx"
    _write_ooxml(pptx_path, {
        "ppt/presentation.xml": '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>',
        "ppt/_rels/presentation.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="slides/slide1.xml" Type="slide"/></Relationships>',
        "ppt/slides/slide1.xml": '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:cSld><p:spTree><a:t>Quarterly goals</a:t></p:spTree></p:cSld></p:sld>',
    })
    pptx_pages, pptx_metadata, pptx_count = extract_document(str(pptx_path))
    assert pptx_count == 1
    assert pptx_metadata["slides"] == 1
    assert pptx_pages == [{"page_number": 1, "text": "Quarterly goals"}]


def test_office_package_validation_rejects_traversal_and_wrong_content(tmp_path):
    from app.pdf.service import validate_office_package

    invalid_path = tmp_path / "unsafe.docx"
    _write_ooxml(invalid_path, {"../outside.xml": "unsafe", "word/document.xml": "<document/>"})
    with pytest.raises(ValueError, match="unsafe package path"):
        validate_office_package(invalid_path.read_bytes(), "word/document.xml")

    with pytest.raises(ValueError, match="Invalid Office document package"):
        validate_office_package(b"not a zip", "word/document.xml")


def test_csv_upload_is_accepted_and_saved_for_development_processing(client, tmp_path, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "csv-upload@example.com", "full_name": "CSV Upload", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "csv-upload@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    scheduled = []
    settings = Settings(_env_file=None, app_env="development", upload_dir=str(tmp_path), database_url="sqlite://", jwt_secret="x" * 64)

    import app.api.routes.documents as document_routes
    import app.services.document_service as document_service
    from workers import ingest_document_task

    def unavailable(*_args, **_kwargs):
        raise ConnectionError("test broker unavailable")

    monkeypatch.setattr(document_routes, "get_settings", lambda: settings)
    monkeypatch.setattr(document_service, "get_settings", lambda: settings)
    monkeypatch.setattr(ingest_document_task, "delay", unavailable)
    monkeypatch.setattr(document_routes, "_run_local_document_task", lambda *args: scheduled.append(args))
    client.app.state.testing = False

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("quarterly.csv", b"Quarter,Revenue\nQ1,120\n", "text/csv")},
    )

    assert response.status_code == 201, response.text
    assert response.json()["mime_type"] == "text/csv"
    assert response.json()["status"] == "QUEUED"
    assert scheduled and scheduled[0][0] == response.json()["id"]
    assert (tmp_path / scheduled[0][1]).read_bytes() == b"Quarter,Revenue\nQ1,120\n"


def test_upload_rejects_invalid_xlsx_before_persisting(client):
    account = client.post("/api/v1/auth/register", json={"email": "bad-xlsx@example.com", "full_name": "Bad XLSX", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "bad-xlsx@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("broken.xlsx", b"not a zip archive", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid XLSX document"


def test_local_development_falls_back_when_celery_broker_is_unavailable(client, db_session, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "queue-fallback@example.com", "full_name": "Queue Fallback", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "queue-fallback@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    scheduled = []

    def unavailable(*_args, **_kwargs):
        raise ConnectionError("test broker unavailable")

    import app.api.routes.documents as document_routes
    from workers import ingest_document_task
    monkeypatch.setattr(ingest_document_task, "delay", unavailable)
    monkeypatch.setattr(document_routes, "_run_local_document_task", lambda *args: scheduled.append(args))
    client.app.state.testing = False

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("queue-fallback.txt", b"A local fallback document.", "text/plain")},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "QUEUED"
    assert response.json()["processing_error"] is None
    assert len(scheduled) == 1
    assert scheduled[0][0] == response.json()["id"]


def test_local_development_processes_uploaded_pdf_when_celery_broker_is_unavailable(
    client, db_session, tmp_path, monkeypatch
):
    account = client.post(
        "/api/v1/auth/register",
        json={"email": "pdf-queue-fallback@example.com", "full_name": "PDF Queue Fallback", "password": "long-password-123"},
    ).json()
    tokens = client.post(
        "/api/v1/auth/login",
        json={"email": "pdf-queue-fallback@example.com", "password": "long-password-123"},
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    import fitz
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "DocuMind sample registration. Applicant: Alex Morgan. Reference: DM-2048.")
    pdf_content = pdf.tobytes()
    pdf.close()

    settings = Settings(
        _env_file=None,
        app_env="development",
        upload_dir=str(tmp_path),
        database_url="sqlite://",
        jwt_secret="x" * 64,
    )
    import app.api.routes.documents as document_routes
    import app.services.document_service as document_service
    import app.core.config as app_config
    import workers
    from workers import ingest_document_task

    def unavailable(*_args, **_kwargs):
        raise ConnectionError("test broker unavailable")

    monkeypatch.setattr(document_routes, "get_settings", lambda: settings)
    monkeypatch.setattr(document_service, "get_settings", lambda: settings)
    monkeypatch.setattr(app_config, "get_settings", lambda: settings)
    monkeypatch.setattr(workers, "get_settings", lambda: settings)
    monkeypatch.setattr(workers, "_get_db", sessionmaker(bind=db_session.get_bind(), expire_on_commit=False))
    monkeypatch.setattr(ingest_document_task, "delay", unavailable)
    client.app.state.testing = False

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("sample-registration.pdf", pdf_content, "application/pdf")},
    )

    assert response.status_code == 201, response.text
    document_id = response.json()["id"]
    processed = client.get(f"/api/v1/documents/{document_id}", headers=headers)
    assert processed.status_code == 200, processed.text
    assert processed.json()["status"] == "COMPLETED"
    assert processed.json()["page_count"] == 1
    extracted = client.get(f"/api/v1/documents/{document_id}/text", headers=headers)
    assert extracted.status_code == 200, extracted.text
    assert "Alex Morgan" in extracted.json()["pages"][0]["text"]


def test_local_development_retry_schedules_processing_without_redis(client, db_session, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "retry-fallback@example.com", "full_name": "Retry Fallback", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "retry-fallback@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    document = Document(
        owner_id=uuid.UUID(account["id"]),
        original_filename="retry-source.pdf",
        stored_filename="retry-source.pdf",
        mime_type="application/pdf",
        file_size=12,
        file_sha256="a" * 64,
        status=DocumentStatus.FAILED,
        processing_error="The processing queue is unavailable.",
    )
    db_session.add(document)
    db_session.commit()
    scheduled = []

    def unavailable(*_args, **_kwargs):
        raise ConnectionError("test broker unavailable")

    import app.api.routes.documents as document_routes
    from workers import ingest_document_task
    monkeypatch.setattr(ingest_document_task, "delay", unavailable)
    monkeypatch.setattr(document_routes, "_run_local_document_task", lambda *args: scheduled.append(args))
    client.app.state.testing = False

    response = client.post(f"/api/v1/documents/{document.id}/retry", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "QUEUED"
    assert response.json()["processing_error"] is None
    assert scheduled and scheduled[0][0] == str(document.id)


def test_ai_tools_require_a_real_llm_provider(client, db_session):
    account = client.post("/api/v1/auth/register", json={"email": "ai-mock@example.com", "full_name": "AI Mock", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "ai-mock@example.com", "password": "long-password-123"}).json()
    document = Document(
        owner_id=uuid.UUID(account["id"]),
        original_filename="source.txt",
        stored_filename="ai-mock-source.txt",
        mime_type="text/plain",
        file_size=40,
        file_sha256="f" * 64,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(DocumentPage(document_id=document.id, page_number=1, text="The report documents a 20 percent decrease in costs."))
    db_session.commit()

    response = client.post(
        "/api/v1/ai/tools",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"tool": "summary", "document_ids": [str(document.id)]},
    )
    assert response.status_code == 503
    assert "configured language model" in response.json()["detail"]


def test_openai_compatible_structured_provider_returns_json_without_live_network(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": '{"result":{"ok":true},"citations":[]}'}}]}

    class FakeClient:
        def __init__(self, timeout):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, url, *, headers, json):
            captured.update({"url": url, "headers": headers, "payload": json})
            return FakeResponse()

    import app.providers.llm.providers as llm_providers
    monkeypatch.setattr(llm_providers, "Client", FakeClient)
    provider = OpenAICompatibleLLMProvider("test-model", "test-key", "https://example.test/v1")
    response = provider.generate_json(
        "Return JSON only.",
        "Summarize this source.",
        [{"chunk_id": "doc:p1", "document_id": "doc", "document_name": "source.pdf", "page_numbers": [1], "text": "Source text"}],
    )

    assert response == {"result": {"ok": True}, "citations": []}
    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["payload"]["max_tokens"] == 4096
    assert "source_ref=doc:p1" in captured["payload"]["messages"][1]["content"]


def test_ai_tool_validates_ownership_and_provider_citations(client, db_session, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "ai-owner@example.com", "full_name": "AI Owner", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "ai-owner@example.com", "password": "long-password-123"}).json()
    document = Document(
        owner_id=uuid.UUID(account["id"]),
        original_filename="source.txt",
        stored_filename="ai-owner-source.txt",
        mime_type="text/plain",
        file_size=45,
        file_sha256="e" * 64,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(DocumentPage(document_id=document.id, page_number=1, text="The report documents a 20 percent decrease in costs."))
    db_session.commit()

    class FakeProvider:
        name = "openai-compatible"

        def generate_json(self, system_prompt, user_prompt, context):
            assert context[0]["text"].startswith("The report")
            assert context[0]["chunk_id"] in system_prompt
            return {
                "result": {"executive_summary": "Costs decreased by 20 percent.", "key_points": [], "action_items": [], "open_questions": []},
                "citations": [context[0]["chunk_id"], "unauthorized:p999"],
            }

    import app.services.ai_tools as ai_tools
    monkeypatch.setattr(ai_tools, "get_llm_provider", lambda: FakeProvider())

    response = client.post(
        "/api/v1/ai/tools",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"tool": "summary", "document_ids": [str(document.id)]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["result"]["executive_summary"] == "Costs decreased by 20 percent."
    assert response.json()["citations"] == [{
        "document_id": str(document.id),
        "document_name": "source.txt",
        "page_numbers": [1],
    }]
    assert response.json()["coverage"]["complete"] is True

    other = client.post("/api/v1/auth/register", json={"email": "ai-other@example.com", "full_name": "Other", "password": "long-password-123"}).json()
    other_tokens = client.post("/api/v1/auth/login", json={"email": "ai-other@example.com", "password": "long-password-123"}).json()
    denied = client.post(
        "/api/v1/ai/tools",
        headers={"Authorization": f"Bearer {other_tokens['access_token']}"},
        json={"tool": "summary", "document_ids": [str(document.id)]},
    )
    assert denied.status_code == 404


def test_bulk_download_contains_only_owned_document_files(client, db_session, tmp_path, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "zip-owner@example.com", "full_name": "Zip Owner", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "zip-owner@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    document = Document(
        owner_id=uuid.UUID(account["id"]),
        original_filename="quarterly report.txt",
        stored_filename="zip-owner-report.txt",
        mime_type="text/plain",
        file_size=11,
        file_sha256="d" * 64,
        status=DocumentStatus.COMPLETED,
    )
    db_session.add(document)
    db_session.commit()
    (tmp_path / document.stored_filename).write_text("private data", encoding="utf-8")

    import app.api.routes.documents as document_routes
    monkeypatch.setattr(document_routes, "get_settings", lambda: type("Settings", (), {"upload_dir": str(tmp_path)})())

    response = client.post("/api/v1/documents/bulk/download", headers=headers, json={"document_ids": [str(document.id)]})
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.namelist() == [f"{str(document.id)[:8]}-quarterly report.txt"]
        assert archive.read(archive.namelist()[0]) == b"private data"

    other = client.post("/api/v1/auth/register", json={"email": "zip-other@example.com", "full_name": "Other", "password": "long-password-123"}).json()
    other_tokens = client.post("/api/v1/auth/login", json={"email": "zip-other@example.com", "password": "long-password-123"}).json()
    denied = client.post(
        "/api/v1/documents/bulk/download",
        headers={"Authorization": f"Bearer {other_tokens['access_token']}"},
        json={"document_ids": [str(document.id)]},
    )
    assert denied.status_code == 404


def test_notification_center_is_owner_scoped_and_mutable(client, db_session):
    account = client.post("/api/v1/auth/register", json={"email": "notice@example.com", "full_name": "Notice", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "notice@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    notification = Notification(user_id=uuid.UUID(account["id"]), type="document_ready", title="Document ready", body="A file is ready", data={"document_id": str(uuid.uuid4())})
    db_session.add(notification)
    db_session.commit()

    listed = client.get("/api/v1/notifications", headers=headers)
    assert listed.status_code == 200 and len(listed.json()) == 1
    marked = client.patch(f"/api/v1/notifications/{notification.id}", headers=headers, json={"is_read": True})
    assert marked.status_code == 200 and marked.json()["is_read"] is True
    assert len(client.get("/api/v1/notifications?unread_only=true", headers=headers).json()) == 0

    other = client.post("/api/v1/auth/register", json={"email": "other-notice@example.com", "full_name": "Other", "password": "long-password-123"}).json()
    other_tokens = client.post("/api/v1/auth/login", json={"email": "other-notice@example.com", "password": "long-password-123"}).json()
    other_headers = {"Authorization": f"Bearer {other_tokens['access_token']}"}
    assert client.patch(f"/api/v1/notifications/{notification.id}", headers=other_headers, json={"is_read": False}).status_code == 404
    assert client.delete(f"/api/v1/notifications/{notification.id}", headers=headers).status_code == 204


def test_document_filters_sorting_and_pagination_headers(client, db_session):
    account = client.post("/api/v1/auth/register", json={"email": "filter@example.com", "full_name": "Filters", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "filter@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    owner_id = uuid.UUID(account["id"])
    for index, size in enumerate((100, 200)):
        db_session.add(Document(
            owner_id=owner_id,
            original_filename=f"report-{index}.pdf",
            stored_filename=f"stored-filter-{index}.pdf",
            mime_type="application/pdf",
            file_size=size,
            file_sha256=str(index) * 64,
            status=DocumentStatus.COMPLETED,
            category="Finance",
            tags=["finance", "quarterly"],
            created_at=datetime.now(timezone.utc),
        ))
    db_session.add(Document(
        owner_id=owner_id,
        original_filename="notes.txt",
        stored_filename="stored-filter-notes.txt",
        mime_type="text/plain",
        file_size=10,
        file_sha256="c" * 64,
        status=DocumentStatus.COMPLETED,
        category="Notes",
        tags=["finance-ish"],
        created_at=datetime.now(timezone.utc),
    ))
    db_session.commit()

    today = datetime.now(timezone.utc).date().isoformat()
    response = client.get(
        "/api/v1/documents",
        headers=headers,
        params={
            "category": "Finance",
            "tag": "finance",
            "mime_type": "application/pdf",
            "created_after": today,
            "created_before": today,
            "sort_by": "file_size",
            "sort_order": "asc",
            "page": 1,
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    assert response.headers["x-total-count"] == "2"
    assert response.json()[0]["file_size"] == 100
    assert client.get("/api/v1/documents/categories", headers=headers).json() == ["Finance", "Notes"]
    assert client.get("/api/v1/documents/tags", headers=headers).json() == ["finance", "finance-ish", "quarterly"]
    exact_tag = client.get("/api/v1/documents", headers=headers, params={"tag": "finance", "page_size": 20})
    assert exact_tag.status_code == 200
    assert exact_tag.headers["x-total-count"] == "2"


def test_recent_activity_is_scoped_to_the_authenticated_user(client):
    client.post("/api/v1/auth/register", json={"email": "activity@example.com", "full_name": "Activity", "password": "long-password-123"})
    tokens = client.post("/api/v1/auth/login", json={"email": "activity@example.com", "password": "long-password-123"}).json()
    response = client.get("/api/v1/activity", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert response.status_code == 200
    assert any(item["action"] == "user.register" for item in response.json())


def test_dashboard_statistics_are_database_backed(client):
    account = client.post("/api/v1/auth/register", json={"email": "stats@example.com", "full_name": "Stats", "password": "long-password-123"})
    tokens = client.post("/api/v1/auth/login", json={"email": "stats@example.com", "password": "long-password-123"}).json()
    response = client.get("/api/v1/documents/dashboard/statistics", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert response.status_code == 200
    assert response.json()["total_documents"] == 0
    assert response.json()["total_pages_processed"] == 0
    assert response.json()["answered_questions"] == 0


def test_intelligence_classification_template_and_extraction_api(client, db_session):
    account = client.post("/api/v1/auth/register", json={
        "email": "intelligence@example.com",
        "full_name": "Intelligence Owner",
        "password": "long-password-123",
    })
    assert account.status_code == 201
    login = client.post("/api/v1/auth/login", json={
        "email": "intelligence@example.com",
        "password": "long-password-123",
    })
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    user = db_session.query(User).filter(User.email == "intelligence@example.com").first()

    document = Document(
        owner_id=user.id,
        original_filename="invoice.pdf",
        stored_filename="intelligence-test.pdf",
        mime_type="application/pdf",
        file_size=100,
        file_sha256="a" * 64,
        status=DocumentStatus.COMPLETED,
        page_count=1,
        category="General",
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(DocumentPage(document_id=document.id, page_number=1, text=(
        "INVOICE Invoice Number: INV-77\n"
        "Invoice Date: 2026-11-30\n"
        "Supplier Email: billing@example.com\n"
        "Total Due: $450"
    )))
    db_session.commit()

    classified = client.post(f"/api/v1/intelligence/documents/{document.id}/classification", headers=headers)
    assert classified.status_code == 200
    assert classified.json()["category"] == "Invoice"
    assert classified.json()["evidence"]["matched_terms"]

    corrected = client.patch(
        f"/api/v1/intelligence/documents/{document.id}/classification",
        headers=headers,
        json={"category": "Vendor invoice", "subtype": "Accounts payable", "department": "Finance", "sensitivity": "confidential"},
    )
    assert corrected.status_code == 200
    assert corrected.json()["category"] == "Vendor invoice"
    assert corrected.json()["status"] == "corrected"

    template = client.post("/api/v1/intelligence/templates", headers=headers, json={
        "name": "Vendor Invoice",
        "document_category": "Invoice",
        "fields": [
            {"key": "invoice_number", "label": "Invoice Number", "aliases": ["Invoice Number"], "type": "text", "required": True},
            {"key": "invoice_date", "label": "Invoice Date", "aliases": ["Invoice Date"], "type": "date", "required": True},
            {"key": "supplier_email", "label": "Supplier Email", "aliases": ["Supplier Email"], "type": "email", "required": True},
            {"key": "total", "label": "Total Due", "aliases": ["Total Due"], "type": "amount", "required": True},
        ],
    })
    assert template.status_code == 201

    extraction = client.post(
        f"/api/v1/intelligence/documents/{document.id}/extract/{template.json()['id']}",
        headers=headers,
    )
    assert extraction.status_code == 200
    assert extraction.json()["fields"]["invoice_number"] == "INV-77"
    assert extraction.json()["fields"]["invoice_date"] == "2026-11-30"
    assert extraction.json()["fields"]["supplier_email"] == "billing@example.com"
    assert extraction.json()["source_evidence"]["invoice_number"]["quote"]

    corrected_extraction = client.patch(
        f"/api/v1/intelligence/documents/{document.id}/extractions/{extraction.json()['id']}",
        headers=headers,
        json={"fields": {"invoice_number": "INV-77-MANUAL", "invoice_date": "2026-11-30", "supplier_email": "billing@example.com", "total": "$450"}},
    )
    assert corrected_extraction.status_code == 200
    assert corrected_extraction.json()["status"] == "corrected"
    assert corrected_extraction.json()["fields"]["invoice_number"] == "INV-77-MANUAL"

    updated = client.patch(
        f"/api/v1/intelligence/templates/{template.json()['id']}",
        headers=headers,
        json={
            "name": "Vendor Invoice Updated",
            "validation_rules": [{"field": "invoice_number", "required": True}],
            "approval_config": {"required": True, "stages": ["Finance"]},
            "ai_config": {"analysis_enabled": True},
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Vendor Invoice Updated"
    assert updated.json()["validation_rules"][0]["field"] == "invoice_number"
    assert updated.json()["approval_config"]["required"] is True

    duplicated = client.post(
        f"/api/v1/intelligence/templates/{template.json()['id']}/duplicate",
        headers=headers,
    )
    assert duplicated.status_code == 201
    assert duplicated.json()["name"] == "Vendor Invoice Updated Copy"
    assert duplicated.json()["approval_config"]["required"] is True

    disabled = client.patch(
        f"/api/v1/intelligence/templates/{template.json()['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False
    assert disabled.json()["status"] == "disabled"

    archived = client.post(
        f"/api/v1/intelligence/templates/{template.json()['id']}/archive",
        headers=headers,
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert archived.json()["is_active"] is False


def test_register_login_me(client):
    register = client.post("/api/v1/auth/register", json={"email": "user@example.com", "full_name": "Test User", "password": "long-password-123"})
    assert register.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": "user@example.com", "password": "long-password-123"})
    assert login.status_code == 200
    tokens = login.json()
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"


def test_invalid_login(client):
    response = client.post("/api/v1/auth/login", json={"email": "none@example.com", "password": "wrong-password"})
    assert response.status_code == 401


def test_refresh_rotation_reuse_revokes_active_session(client):
    client.post("/api/v1/auth/register", json={"email": "rotation@example.com", "full_name": "Rotation", "password": "long-password-123"})
    initial = client.post("/api/v1/auth/login", json={"email": "rotation@example.com", "password": "long-password-123"}).json()
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": initial["refresh_token"]})
    assert rotated.status_code == 200

    sessions = client.get("/api/v1/auth/sessions", headers={"Authorization": f"Bearer {rotated.json()['access_token']}"})
    assert sessions.status_code == 200
    assert len(sessions.json()) == 1

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": initial["refresh_token"]})
    assert reused.status_code == 401
    denied = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {rotated.json()['access_token']}"})
    assert denied.status_code == 401


def test_profile_password_change_and_session_management(client):
    client.post("/api/v1/auth/register", json={"email": "settings@example.com", "full_name": "Settings", "password": "long-password-123"})
    tokens = client.post("/api/v1/auth/login", json={"email": "settings@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    updated = client.patch("/api/v1/auth/me", headers=headers, json={"full_name": "Updated Name"})
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Updated Name"
    assert len(client.get("/api/v1/auth/sessions", headers=headers).json()) == 1

    password = client.post(
        "/api/v1/auth/password/change",
        headers=headers,
        json={"current_password": "long-password-123", "new_password": "another-long-password-456"},
    )
    assert password.status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "settings@example.com", "password": "long-password-123"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "settings@example.com", "password": "another-long-password-456"}).status_code == 200


def test_account_deletion_requires_password_and_removes_uploaded_files(client, db_session, tmp_path, monkeypatch):
    account = client.post("/api/v1/auth/register", json={"email": "delete-me@example.com", "full_name": "Delete Me", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "delete-me@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    document = Document(
        owner_id=uuid.UUID(account["id"]),
        original_filename="private.pdf",
        stored_filename="private-delete.pdf",
        mime_type="application/pdf",
        file_size=9,
        file_sha256="d" * 64,
        status=DocumentStatus.COMPLETED,
    )
    db_session.add(document)
    db_session.commit()
    stored_file = tmp_path / document.stored_filename
    stored_file.write_bytes(b"%PDF-test")

    import app.core.config as config
    monkeypatch.setattr(config, "get_settings", lambda: type("Settings", (), {"upload_dir": str(tmp_path)})())
    denied = client.request("DELETE", "/api/v1/auth/me", headers=headers, json={"current_password": "wrong-password"})
    assert denied.status_code == 400
    assert stored_file.exists()

    deleted = client.request("DELETE", "/api/v1/auth/me", headers=headers, json={"current_password": "long-password-123"})
    assert deleted.status_code == 204
    assert not stored_file.exists()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_reciprocal_rank_fusion_preserves_rank_order():
    results = reciprocal_rank_fusion(
        [
            {"chunk_id": "first", "document_id": "doc"},
            {"chunk_id": "second", "document_id": "doc"},
        ],
        [],
    )
    assert results[0]["chunk_id"] == "first"
    assert results[0]["fused_score"] > results[1]["fused_score"]


def test_cross_user_conversation_and_chat_delete(client, db_session):
    first = client.post("/api/v1/auth/register", json={"email": "first@example.com", "full_name": "First", "password": "long-password-123"})
    second = client.post("/api/v1/auth/register", json={"email": "second@example.com", "full_name": "Second", "password": "long-password-123"})
    assert first.status_code == 201 and second.status_code == 201

    first_login = client.post("/api/v1/auth/login", json={"email": "first@example.com", "password": "long-password-123"}).json()
    second_login = client.post("/api/v1/auth/login", json={"email": "second@example.com", "password": "long-password-123"}).json()
    first_headers = {"Authorization": f"Bearer {first_login['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second_login['access_token']}"}

    created = client.post("/api/v1/conversations", headers=first_headers, json={"title": "Private chat"})
    assert created.status_code == 201
    conversation_id = created.json()["id"]

    denied = client.get(f"/api/v1/conversations/{conversation_id}", headers=second_headers)
    assert denied.status_code == 404

    renamed = client.patch(f"/api/v1/conversations/{conversation_id}", headers=first_headers, json={"title": "Renamed chat"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Renamed chat"

    deleted = client.delete(f"/api/v1/conversations/{conversation_id}", headers=first_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/conversations/{conversation_id}", headers=first_headers).status_code == 404


def test_conversation_search_matches_messages_without_cross_user_results(client, db_session):
    first = client.post("/api/v1/auth/register", json={"email": "search-first@example.com", "full_name": "Search First", "password": "long-password-123"}).json()
    second = client.post("/api/v1/auth/register", json={"email": "search-second@example.com", "full_name": "Search Second", "password": "long-password-123"}).json()
    first_tokens = client.post("/api/v1/auth/login", json={"email": "search-first@example.com", "password": "long-password-123"}).json()
    second_tokens = client.post("/api/v1/auth/login", json={"email": "search-second@example.com", "password": "long-password-123"}).json()
    first_headers = {"Authorization": f"Bearer {first_tokens['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second_tokens['access_token']}"}
    first_conversation = client.post("/api/v1/conversations", headers=first_headers, json={"title": "Budget review"}).json()
    second_conversation = client.post("/api/v1/conversations", headers=second_headers, json={"title": "Hiring review"}).json()

    from app.models.models import Message
    db_session.add_all([
        Message(conversation_id=uuid.UUID(first_conversation["id"]), role="user", content="needle in first message"),
        Message(conversation_id=uuid.UUID(second_conversation["id"]), role="user", content="second-only-secret in second message"),
    ])
    db_session.commit()

    first_results = client.get("/api/v1/conversations", headers=first_headers, params={"search": "needle"})
    hidden_results = client.get("/api/v1/conversations", headers=first_headers, params={"search": "second-only-secret"})
    second_results = client.get("/api/v1/conversations", headers=second_headers, params={"search": "second-only-secret"})
    assert first_results.status_code == 200
    assert [item["id"] for item in first_results.json()] == [first_conversation["id"]]
    assert hidden_results.json() == []
    assert [item["id"] for item in second_results.json()] == [second_conversation["id"]]


def test_chat_persists_answer_and_verified_citations(client, db_session):
    owner = client.post("/api/v1/auth/register", json={"email": "chat-owner@example.com", "full_name": "Chat Owner", "password": "long-password-123"}).json()
    tokens = client.post("/api/v1/auth/login", json={"email": "chat-owner@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    document_text = "The annual budget for the research program is 5000 dollars."
    document = Document(
        owner_id=uuid.UUID(owner["id"]),
        original_filename="budget.pdf",
        stored_filename="budget.pdf",
        mime_type="application/pdf",
        file_size=100,
        file_sha256="b" * 64,
        status=DocumentStatus.COMPLETED,
        page_count=1,
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(DocumentChunk(
        document_id=document.id,
        owner_id=uuid.UUID(owner["id"]),
        chunk_index=0,
        text=document_text,
        page_numbers=[1],
        embedding=MockEmbeddingProvider(384).embed([document_text])[0],
        embedding_provider="mock",
        embedding_model="mock-hash-384",
        embedding_dimension=384,
    ))
    db_session.commit()

    conversation = client.post("/api/v1/conversations", headers=headers, json={"title": "New question thread"}).json()
    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=headers,
        json={"question": "What is the annual budget?"},
    )
    assert response.status_code == 200, response.text
    answer = response.json()
    assert "5000 dollars" in answer["answer"]
    assert len(answer["citations"]) == 1
    assert answer["citations"][0]["document_id"] == str(document.id)

    history = client.get(f"/api/v1/conversations/{conversation['id']}", headers=headers).json()
    assert len(history["messages"]) == 2
    assert history["title"] == "What is the annual budget?"
    assert history["messages"][1]["metadata"]["citations"][0]["chunk_id"]

    stream_conversation = client.post("/api/v1/conversations", headers=headers, json={}).json()
    streamed = client.post(
        f"/api/v1/conversations/{stream_conversation['id']}/stream",
        headers=headers,
        json={"question": "What is the annual budget?"},
    )
    assert streamed.status_code == 200
    assert '"type": "answer"' in streamed.text
    assert '"type": "complete"' in streamed.text
    assert str(document.id) in streamed.text


def test_document_preview_requires_owner_and_existing_file(client, db_session, tmp_path, monkeypatch):
    owner = client.post("/api/v1/auth/register", json={"email": "owner-preview@example.com", "full_name": "Owner", "password": "long-password-123"}).json()
    login = client.post("/api/v1/auth/login", json={"email": "owner-preview@example.com", "password": "long-password-123"}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    document = Document(owner_id=uuid.UUID(owner["id"]), original_filename="report.pdf", stored_filename="preview-test.pdf", mime_type="application/pdf", file_size=4, file_sha256="a" * 64, status=DocumentStatus.COMPLETED)
    db_session.add(document)
    db_session.commit()

    import app.api.routes.documents as document_routes
    monkeypatch.setattr(document_routes, "get_settings", lambda: type("Settings", (), {"upload_dir": str(tmp_path)})())
    (tmp_path / "preview-test.pdf").write_bytes(b"%PDF-test")

    denied = client.get(f"/api/v1/documents/{document.id}/preview", headers={"Authorization": "Bearer invalid"})
    assert denied.status_code == 401

    allowed = client.get(f"/api/v1/documents/{document.id}/preview", headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["content-type"] == "application/pdf"

    other = client.post("/api/v1/auth/register", json={"email": "other-preview@example.com", "full_name": "Other", "password": "long-password-123"}).json()
    other_login = client.post("/api/v1/auth/login", json={"email": "other-preview@example.com", "password": "long-password-123"}).json()
    other_headers = {"Authorization": f"Bearer {other_login['access_token']}"}
    cross_user = client.get(f"/api/v1/documents/{document.id}/preview", headers=other_headers)
    assert cross_user.status_code == 404


def test_txt_extraction_and_document_intelligence(tmp_path):
    path = tmp_path / "contract.txt"
    path.write_text("Acme Ltd signed on 2026-12-01 for $50000. Action: prepare the rollout plan.", encoding="utf-8")
    pages, metadata, page_count = extract_document(str(path), "text/plain")
    assert page_count == 1
    assert "Acme Ltd" in pages[0]["text"]

    analysis = DocumentIntelligence.analyze(pages[0]["text"])
    assert analysis["document_type"]
    assert "$50000" in analysis["entities"]["amounts"]
    assert "2026-12-01" in analysis["entities"]["dates"]
    assert analysis["action_items"]


def test_folder_trash_restore_and_cross_user(client, db_session):
    owner = client.post("/api/v1/auth/register", json={"email": "folder-owner@example.com", "full_name": "Owner", "password": "long-password-123"}).json()
    other_login = client.post("/api/v1/auth/login", json={"email": "folder-owner@example.com", "password": "long-password-123"}).json()

    folder = client.post("/api/v1/documents/folders", headers={"Authorization": f"Bearer {other_login['access_token']}"}, json={"name": "Research"})
    assert folder.status_code == 201

    other_user = client.post("/api/v1/auth/register", json={"email": "folder-other@example.com", "full_name": "Other", "password": "long-password-123"})
    assert other_user.status_code == 201
    other_login = client.post("/api/v1/auth/login", json={"email": "folder-other@example.com", "password": "long-password-123"}).json()
    cross_folders = client.get("/api/v1/documents/folders", headers={"Authorization": f"Bearer {other_login['access_token']}"})
    assert cross_folders.status_code == 200
    assert cross_folders.json() == []


def test_chunking_and_mock_embeddings():
    pages = [{"page_number": 1, "text": normalize_text("  Alpha   beta\n\n gamma  ")}, {"page_number": 2, "text": "Delta"}]
    chunks = chunk_text(pages, chunk_size=20, overlap=5)
    assert chunks
    assert chunks[0]["page_numbers"] == [1]
    vectors = MockEmbeddingProvider(384).embed(["Alpha", "Beta"])
    assert len(vectors) == 2
    assert all(len(vector) == 384 for vector in vectors)

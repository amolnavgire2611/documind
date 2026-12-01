# Author: Amol Navgire
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
import uuid
from typing import Optional
import json
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import Conversation, Message, User, MessageCitation
from app.providers.llm.providers import get_llm_provider
from app.services.retrieval import get_document_context, detect_insufficient_evidence, validate_document_scope
from app.schemas.schemas import AnswerOut, ConversationCreate, ConversationDetail, ConversationOut, ConversationRename, MessageOut, QuestionRequest
from app.services.conversation_service import ConversationService
from app.services.audit_service import AuditService
from app.services.usage_service import UsageService
from app.services.authorization import conversation_access_condition

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _get_conversation_service(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ConversationService:
    return ConversationService(db, user)


@router.post("", response_model=ConversationOut, status_code=201)
def create_conversation(
    payload: ConversationCreate,
    conv_service: ConversationService = Depends(_get_conversation_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        conversation = conv_service.create(payload.title, payload.workspace_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="Workspace conversation permission required") from exc
    AuditService(db).log("conversation.create", "conversation", str(conversation.id), details={"title": conversation.title})
    return conversation


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    response: Response,
    conv_service: ConversationService = Depends(_get_conversation_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = conv_service.list(skip=(page - 1) * page_size, limit=page_size, search=search)
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Page"] = str(page)
    response.headers["X-Page-Size"] = str(page_size)
    return items


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: uuid.UUID,
    conv_service: ConversationService = Depends(_get_conversation_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = conv_service.get(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = [MessageOut(id=m.id, role=m.role, content=m.content, metadata=m.metadata_json, created_at=m.created_at) for m in conversation.messages]
    return ConversationDetail(id=conversation.id, workspace_id=conversation.workspace_id, title=conversation.title, created_at=conversation.created_at, updated_at=conversation.updated_at, messages=messages)


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationRename,
    conv_service: ConversationService = Depends(_get_conversation_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = conv_service.rename(conversation_id, payload.title)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    AuditService(db).log("conversation.rename", "conversation", str(conversation_id), details={"title": payload.title})
    return conversation


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: uuid.UUID,
    conv_service: ConversationService = Depends(_get_conversation_service),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not conv_service.delete(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    AuditService(db).log("conversation.delete", "conversation", str(conversation_id))
    return None


@router.get("/{conversation_id}/export")
def export_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id, conversation_access_condition(user)))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    lines = [f"#{conversation.title}", ""]
    for message in conversation.messages:
        role = "User" if message.role == "user" else "Assistant"
        lines.extend([f"## {role}", message.content, ""])
    text = "\n".join(lines)
    return PlainTextResponse(text, headers={"Content-Disposition": f"attachment; filename=conversation-{conversation.id}.txt"})


@router.post("/{conversation_id}/messages", response_model=AnswerOut)
def send_message(
    conversation_id: uuid.UUID,
    payload: QuestionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    conv_service: ConversationService = Depends(_get_conversation_service),
):
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id, conversation_access_condition(user)))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    usage_service = UsageService(db, user)

    conv_service.add_message(conversation_id, "user", payload.question)

    try:
        evidence, query_info = get_document_context(
            conversation.id, db, user, payload.question,
            top_k=5, document_ids=payload.document_ids
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Conversation or selected document not found") from exc

    try:
        llm_provider = get_llm_provider()
        raw = llm_provider.generate(payload.question, evidence)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    usage_service.record("chat", 1, tokens_input=query_info.get("semantic_count", 0), tokens_output=len(raw.get("answer", "").split()))

    authorized = {item["chunk_id"]: item for item in evidence}
    citations: list[dict] = []
    for citation in raw.get("citations", []):
        item = authorized.get(str(citation.get("chunk_id")))
        if item:
            citations.append({
                "document_id": item["document_id"],
                "document_name": item["document_name"],
                "page_numbers": item["page_numbers"],
                "chunk_id": item["chunk_id"],
                "excerpt": item["text"][:300],
            })

    insufficiency = detect_insufficient_evidence(evidence, payload.question)

    answer = AnswerOut(
        answer=str(raw.get("answer", "Insufficient evidence.")),
        insufficient_evidence=bool(raw.get("insufficient_evidence", not evidence or insufficiency["insufficient_evidence"])),
        citations=citations,
    )

    msg = conv_service.add_message(conversation_id, "assistant", answer.answer, metadata={
        "insufficient_evidence": answer.insufficient_evidence,
        "citations": [c.model_dump(mode="json") for c in answer.citations],
        "query_info": query_info,
    })

    for citation in answer.citations:
        db.add(MessageCitation(
            message_id=msg.id,
            document_id=citation.document_id,
            chunk_id=citation.chunk_id,
            page_numbers=citation.page_numbers,
            excerpt=citation.excerpt,
        ))
    db.commit()

    AuditService(db, user).log("conversation.message", "conversation", str(conversation_id), details={"citation_count": len(answer.citations)})
    db.commit()

    return answer


@router.post("/{conversation_id}/stream")
async def stream_message(
    conversation_id: uuid.UUID,
    payload: QuestionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Server-Sent Events streaming chat endpoint."""
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id, conversation_access_condition(user)))
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    try:
        validate_document_scope(db, user, payload.document_ids, workspace_id=conversation.workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="One or more selected documents were not found") from exc

    usage_service = UsageService(db, user)

    async def event_stream():
        # Save user message
        conv_service = ConversationService(db, user)
        conv_service.add_message(conversation_id, "user", payload.question)
        db.commit()

        # Emit started event
        yield f"data: {json.dumps({'type': 'started', 'conversation_id': str(conversation_id)})}\n\n"

        # Get document context
        evidence, query_info = get_document_context(
            conversation.id, db, user, payload.question,
            top_k=5, document_ids=payload.document_ids
        )

        # Emit retrieval info
        yield f"data: {json.dumps({'type': 'retrieved', 'chunk_count': len(evidence), 'query_info': query_info})}\n\n"

        if not evidence:
            answer_text = "I could not find relevant information in your selected documents to answer this question."
            conv_service.add_message(
                conversation_id,
                "assistant",
                answer_text,
                metadata={"insufficient_evidence": True, "citations": [], "query_info": query_info},
            )
            usage_service.record("chat", 1, tokens_input=0, tokens_output=len(answer_text.split()))
            db.commit()
            yield f"data: {json.dumps({'type': 'answer', 'content': answer_text})}\n\n"
            yield f"data: {json.dumps({'type': 'complete', 'insufficient_evidence': True, 'citations': []})}\n\n"
            return

        # Provider-backed generation yields each upstream token as it arrives.
        try:
            llm_provider = get_llm_provider()
            full_answer = ""
            async for chunk in llm_provider.generate_stream(payload.question, evidence):
                full_answer += chunk
                yield f"data: {json.dumps({'type': 'answer', 'content': chunk})}\n\n"
        except RuntimeError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
            return

        citations = [
            {
                "document_id": str(item["document_id"]),
                "document_name": item["document_name"],
                "page_numbers": item["page_numbers"],
                "chunk_id": str(item["chunk_id"]),
                "excerpt": item["text"][:300],
            }
            for item in evidence
        ]

        insufficiency = detect_insufficient_evidence(evidence, payload.question)
        insufficient = bool(insufficiency["insufficient_evidence"])

        answer_text = full_answer.strip() or "I could not generate an answer from the available evidence."
        msg = conv_service.add_message(conversation_id, "assistant", answer_text, metadata={
            "insufficient_evidence": insufficient,
            "citations": citations,
            "query_info": query_info,
        })

        for citation in citations:
            db.add(MessageCitation(
                message_id=msg.id,
                document_id=uuid.UUID(citation["document_id"]),
                chunk_id=uuid.UUID(citation["chunk_id"]),
                page_numbers=citation["page_numbers"],
                excerpt=citation["excerpt"],
            ))
        usage_service.record("chat", 1, tokens_input=query_info.get("semantic_count", 0), tokens_output=len(answer_text.split()))
        AuditService(db, user).log("conversation.message", "conversation", str(conversation_id), details={"citation_count": len(citations)})
        db.commit()

        yield f"data: {json.dumps({'type': 'complete', 'insufficient_evidence': insufficient, 'citations': citations})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

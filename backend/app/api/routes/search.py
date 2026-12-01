# Author: Amol Navgire
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import SearchRequest, SearchResult
from app.services.retrieval import hybrid_retrieval

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=list[SearchResult])
def semantic_search(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        results, _query_info = hybrid_retrieval(
            payload.query,
            db,
            user,
            top_k=payload.top_k,
            document_ids=payload.document_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="One or more selected documents were not found") from exc
    return [
        SearchResult(
            chunk_id=result["chunk_id"],
            document_id=result["document_id"],
            document_name=result["document_name"],
            page_numbers=result["page_numbers"],
            text=result["text"],
            score=result["score"],
        )
        for result in results
    ]

# Author: Amol Navgire
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.document_intelligence import AIToolRequest, AIToolResponse
from app.services.ai_tools import AIToolError, AIToolPermissionDenied, AIToolResourceNotFound, run_ai_tool

router = APIRouter(prefix="/ai/tools", tags=["ai tools"])


@router.post("", response_model=AIToolResponse)
def run_tool(payload: AIToolRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return run_ai_tool(db, user, payload.tool, payload.document_ids, payload.focus)
    except AIToolError as exc:
        status_code = 403 if isinstance(exc, AIToolPermissionDenied) else 503 if "configured language model" in str(exc) else 404 if isinstance(exc, AIToolResourceNotFound) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

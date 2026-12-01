# Author: Amol Navgire
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.schemas import UsageSummaryOut
from app.services.usage_service import UsageService

router = APIRouter(prefix="/usage", tags=["usage"])


@router.get("", response_model=UsageSummaryOut)
def usage_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return UsageService(db, user).get_summary()

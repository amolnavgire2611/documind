# Author: Amol Navgire
import uuid
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token_claims
from app.db.session import get_db
from app.models.models import User, UserSession
from sqlalchemy import select
from datetime import datetime, timezone
from app.security.session_cookies import ACCESS_COOKIE, require_csrf


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    cookie_authenticated = False
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    else:
        token = request.cookies.get(ACCESS_COOKIE, "")
        cookie_authenticated = bool(token)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing access token")
    if cookie_authenticated and request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_csrf(request)
    try:
        subject, jti = decode_access_token_claims(token)
        user_id = uuid.UUID(subject)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user")
    if jti:
        now = datetime.now(timezone.utc)
        active_session = db.scalar(
            select(UserSession.id).where(
                UserSession.user_id == user.id,
                UserSession.access_token_jti == jti,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        )
        if not active_session:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has expired or been revoked")
    return user

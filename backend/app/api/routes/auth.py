# Author: Amol Navgire
import hashlib
from datetime import datetime, timezone
import ipaddress

from fastapi import APIRouter, Depends, HTTPException, status, Header, Response, Request
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.core.config import get_settings
from app.models.models import User
from app.schemas.schemas import (
    AccountDeleteRequest,
    EmailVerifyRequest,
    EmailVerifyOut,
    LockoutStatusOut,
    Login,
    MfaDisableRequest,
    MfaSetupOut,
    MfaVerifyOut,
    MfaVerifyRequest,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetOut,
    PasswordResetRequest,
    RefreshRequest,
    ResendVerificationRequest,
    TokenPair,
    UserCreate,
    UserOut,
    UserProfileUpdate,
    UserSessionOut,
)
from app.services.auth_service import AuthService
from app.services.audit_service import AuditService
from app.security.session_cookies import (
    REFRESH_COOKIE,
    clear_session_cookies,
    require_csrf,
    require_same_origin,
    set_session_cookies,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserCreate,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
):
    try:
        user = auth_service.register(payload.email, payload.full_name, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    AuditService(db, user).log("user.register", "user", str(user.id))
    return user


@router.post("/login", response_model=TokenPair)
def login(
    payload: Login,
    request: Request,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
    user_agent: str | None = Header(default=None),
):
    user = auth_service.authenticate(payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    client_ip = request.client.host if request.client else None
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            try:
                client_ip = str(ipaddress.ip_address(forwarded.split(",")[-1].strip()))
            except ValueError:
                client_ip = request.client.host if request.client else None
    access_token, refresh_token, _session_record = auth_service.login(
        user, user_agent=(user_agent or "")[:500] or None, ip_address=(client_ip or "")[:64] or None
    )
    AuditService(db, user).log("user.login", "user", str(user.id))
    return TokenPair(access_token=access_token, refresh_token=refresh_token)


@router.post("/session/login", response_model=UserOut)
def cookie_session_login(
    payload: Login,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
    user_agent: str | None = Header(default=None),
):
    """Browser login: issue HttpOnly cookies and return no bearer credentials in JSON."""
    require_same_origin(request)
    user = auth_service.authenticate(payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    client_ip = request.client.host if request.client else None
    if get_settings().trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            try:
                client_ip = str(ipaddress.ip_address(forwarded.split(",")[-1].strip()))
            except ValueError:
                client_ip = request.client.host if request.client else None
    access_token, refresh_token, _session_record = auth_service.login(
        user, user_agent=(user_agent or "")[:500] or None, ip_address=(client_ip or "")[:64] or None
    )
    set_session_cookies(response, request, access_token, refresh_token)
    AuditService(db, user).log("user.login", "user", str(user.id), details={"session_mode": "cookie"})
    return user


@router.post("/session/upgrade", response_model=UserOut)
def upgrade_bearer_session(
    payload: RefreshRequest,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    """Exchange an existing bearer + refresh pair for a cookie session during upgrade."""
    require_same_origin(request)
    try:
        access_token, refresh_token, _session_record = auth_service.refresh_tokens(
            payload.refresh_token, expected_user_id=user.id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    set_session_cookies(response, request, access_token, refresh_token)
    return user


@router.post("/session/refresh", status_code=204)
def refresh_cookie_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
) -> Response:
    require_same_origin(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session is unavailable")
    require_csrf(request)
    try:
        access_token, new_refresh_token, session_record = auth_service.refresh_tokens(refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    set_session_cookies(response, request, access_token, new_refresh_token)
    user = db.get(User, session_record.user_id)
    if user:
        AuditService(db, user).log("user.session_refresh", "user", str(user.id))
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/session/logout", status_code=204)
def logout_cookie_session(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(_get_auth_service),
) -> Response:
    require_same_origin(request)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if refresh_token:
        require_csrf(request)
        auth_service.logout_refresh_token(refresh_token)
    clear_session_cookies(response, request)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/refresh", response_model=TokenPair)
def refresh(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
):
    try:
        access_token, new_refresh_token, _ = auth_service.refresh_tokens(payload.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
    return TokenPair(access_token=access_token, refresh_token=new_refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    auth_service.logout(payload.refresh_token, user.id)
    AuditService(db).log("user.logout", "user", str(user.id))
    return None


@router.get("/me", response_model=UserOut)
def me(
    db: Session = Depends(get_db),
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserProfileUpdate,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        return auth_service.update_profile(user, payload.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/password/change", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChange,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        auth_service.change_password(user, payload.current_password, payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    clear_session_cookies(response, request)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    payload: AccountDeleteRequest,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        auth_service.delete_account(user, payload.current_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    clear_session_cookies(response, request)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/sessions", response_model=list[UserSessionOut])
def list_sessions(
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    sessions = auth_service.session_repo.get_active_for_user(user.id)
    return [UserSessionOut.model_validate(session) for session in sessions]


@router.delete("/sessions", status_code=status.HTTP_204_NO_CONTENT)
def revoke_sessions(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    auth_service.revoke_all_sessions(user.id)
    clear_session_cookies(response, request)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(
    payload: PasswordResetRequest,
    auth_service: AuthService = Depends(_get_auth_service),
):
    user = auth_service.user_repo.get_by_email(payload.email)
    if user is None:
        return None
    auth_service.create_password_reset_token(user)
    return None


@router.post("/password-reset/confirm", response_model=PasswordResetOut)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    auth_service: AuthService = Depends(_get_auth_service),
):
    try:
        auth_service.complete_password_reset(payload.token, payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PasswordResetOut(reset=True)


@router.post("/verify-email", response_model=EmailVerifyOut)
def verify_email(
    payload: EmailVerifyRequest,
    auth_service: AuthService = Depends(_get_auth_service),
):
    try:
        auth_service.verify_email_token(payload.token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return EmailVerifyOut(verified=True)


@router.post("/resend-verification", status_code=status.HTTP_204_NO_CONTENT)
def resend_verification(
    payload: ResendVerificationRequest,
    auth_service: AuthService = Depends(_get_auth_service),
):
    auth_service.resend_email_verification(payload.email)
    return None


@router.get("/lockout/status", response_model=LockoutStatusOut)
def lockout_status(
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    settings = get_settings()
    return LockoutStatusOut(
        locked=auth_service._is_locked(user),
        locked_until=user.locked_until,
        failed_attempts=user.failed_login_attempts or 0,
        max_attempts=settings.lockout_max_attempts,
    )


@router.get("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    secret, provisioning_uri = auth_service.mfa_setup(user)
    return MfaSetupOut(secret=secret, provisioning_uri=provisioning_uri)


@router.post("/mfa/verify", response_model=MfaVerifyOut)
def mfa_verify(
    payload: MfaVerifyRequest,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    enabled = auth_service.mfa_verify(user, payload.code)
    return MfaVerifyOut(enabled=enabled)


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
def mfa_disable(
    payload: MfaDisableRequest,
    auth_service: AuthService = Depends(_get_auth_service),
    user: User = Depends(get_current_user),
):
    try:
        auth_service.mfa_disable(user, payload.current_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return None

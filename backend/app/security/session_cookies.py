# Author: Amol Navgire
"""Helpers for browser sessions delivered through HttpOnly cookies."""

from __future__ import annotations

import hmac
import secrets

from fastapi import HTTPException, Request, Response

from app.core.config import get_settings


ACCESS_COOKIE = "documind_access"
REFRESH_COOKIE = "documind_refresh"
CSRF_COOKIE = "documind_csrf"


def require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in get_settings().cors_origin_list:
        raise HTTPException(status_code=403, detail="Request origin is not allowed")


def require_csrf(request: Request) -> None:
    cookie_value = request.cookies.get(CSRF_COOKIE, "")
    header_value = request.headers.get("x-csrf-token", "")
    if not cookie_value or not header_value or not hmac.compare_digest(cookie_value, header_value):
        raise HTTPException(status_code=403, detail="A valid CSRF token is required")


def set_session_cookies(response: Response, request: Request, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    secure = settings.app_env.lower() in {"production", "prod"} or request.url.scheme == "https"
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.access_token_expire_minutes * 60,
        path="/api/v1",
        secure=secure,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth/session",
        secure=secure,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        max_age=settings.refresh_token_expire_days * 86400,
        path="/",
        secure=secure,
        httponly=False,
        samesite="lax",
    )


def clear_session_cookies(response: Response, request: Request) -> None:
    settings = get_settings()
    secure = settings.app_env.lower() in {"production", "prod"} or request.url.scheme == "https"
    response.delete_cookie(ACCESS_COOKIE, path="/api/v1", secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth/session", secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=secure, httponly=False, samesite="lax")

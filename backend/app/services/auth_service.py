# Author: Amol Navgire
"""Authentication domain service: registration, login, token management, sessions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.security import create_access_token as issue_access_token, decode_access_token as parse_access_token
from app.auth.security import hash_password as hash_password_value, verify_password as check_password
from app.core.config import get_settings
from app.models.models import (
    Conversation,
    Document,
    DocumentChunk,
    EmailVerificationToken,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    NotificationPreference,
    PasswordResetToken,
    RetentionPolicy,
    User,
    Workspace,
    UserSession,
    RefreshToken,
)
from app.repositories.auth import UserRepository, RefreshTokenRepository, UserSessionRepository
from app.logging import get_logger
from app.utils.email import send_email

logger = get_logger("auth_service")

LOCKOUT_MAX_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30

EMAIL_VERIFY_TTL_MINUTES = 60
PASSWORD_RESET_TTL_MINUTES = 60

MFA_ISSUER = "DocuMind"
MFA_CODE_DIGITS = 6
MFA_INTERVAL_SECONDS = 30

DEFAULT_NOTIFICATION_CHANNELS = ("email", "push")

class AuthService:
    def __init__(self, session: Session):
        self.session = session
        self.settings = get_settings()
        self.user_repo = UserRepository(session)
        self.refresh_repo = RefreshTokenRepository(session)
        self.session_repo = UserSessionRepository(session)

    def hash_password(self, password: str) -> str:
        return hash_password_value(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        return check_password(password, password_hash)

    def register(self, email: str, full_name: str, password: str) -> User:
        normalized = email.lower()
        if self.user_repo.get_by_email(normalized):
            raise ValueError("A user with this email already exists")
        user = User(
            email=normalized,
            full_name=full_name.strip(),
            password_hash=self.hash_password(password),
            is_verified=False,
        )
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        self._create_email_verification_token(user)
        return user

    def authenticate(self, email: str, password: str) -> Optional[User]:
        user = self.user_repo.get_by_email(email)
        if not user or not user.is_active:
            return None
        if self._is_locked(user):
            return None
        if not self.verify_password(password, user.password_hash):
            self._record_failed_attempt(user)
            return None
        self._clear_failed_attempts(user)
        return user

    def _is_locked(self, user: User) -> bool:
        if user.locked_until is None:
            return False
        lock_until = user.locked_until
        if lock_until.tzinfo is None:
            lock_until = lock_until.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) < lock_until

    def _record_failed_attempt(self, user: User) -> None:
        settings = get_settings()
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= settings.lockout_max_attempts:
            user.locked_until = datetime.now(timezone.utc) + timedelta(
                minutes=settings.lockout_duration_minutes
            )
        self.session.add(user)
        self.session.commit()

    def _clear_failed_attempts(self, user: User) -> None:
        user.failed_login_attempts = 0
        user.locked_until = None
        self.session.add(user)
        self.session.commit()

    def create_access_token(self, user_id: str, jti: str | None = None) -> str:
        return issue_access_token(user_id, jti)

    def decode_access_token(self, token: str) -> str:
        return parse_access_token(token)

    def create_refresh_token(self) -> tuple[str, str, datetime]:
        settings = get_settings()
        raw = secrets.token_urlsafe(48)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
        return raw, digest, expires

    def login(
        self,
        user: User,
        user_agent: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> tuple[str, str, UserSession]:
        raw, digest, expires = self.create_refresh_token()
        refresh_token = RefreshToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=expires,
        )
        self.session.add(refresh_token)
        self.session.flush()

        access_token_jti = secrets.token_urlsafe(32)
        access_token = self.create_access_token(str(user.id), access_token_jti)

        session_record = UserSession(
            user_id=user.id,
            refresh_token_id=refresh_token.id,
            access_token_jti=access_token_jti,
            user_agent=user_agent,
            ip_address=ip_address,
            expires_at=expires,
        )
        self.session.add(session_record)
        self.session.commit()

        return access_token, raw, session_record

    def refresh_tokens(
        self,
        old_refresh_token: str,
        expected_user_id: uuid.UUID | None = None,
    ) -> tuple[str, str, UserSession]:
        digest = hashlib.sha256(old_refresh_token.encode()).hexdigest()
        stmt = select(RefreshToken).where(RefreshToken.token_hash == digest)
        if expected_user_id is not None:
            stmt = stmt.where(RefreshToken.user_id == expected_user_id)
        record = self.session.scalar(stmt.with_for_update())
        if not record:
            raise ValueError("Refresh token is invalid or revoked")

        if record.revoked_at is not None:
            self.refresh_repo.revoke_all_for_user(record.user_id)
            self.session_repo.revoke_for_user(record.user_id)
            self.session.commit()
            raise ValueError("Refresh token reuse detected; sign in again")

        now = datetime.now(timezone.utc)
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            record.revoked_at = now
            self.session.commit()
            raise ValueError("Refresh token is expired")

        user = self.session.get(User, record.user_id)
        if not user or not user.is_active:
            raise ValueError("User is unavailable")

        record.revoked_at = now
        self.session.add(record)

        new_raw, new_digest, new_expires = self.create_refresh_token()
        new_refresh = RefreshToken(
            user_id=user.id,
            token_hash=new_digest,
            expires_at=new_expires,
        )
        self.session.add(new_refresh)
        self.session.flush()

        access_token_jti = secrets.token_urlsafe(32)
        access_token = self.create_access_token(str(user.id), access_token_jti)
        session_record = self.session.scalar(
            select(UserSession).where(UserSession.refresh_token_id == record.id).with_for_update()
        )
        if session_record:
            session_record.refresh_token_id = new_refresh.id
            session_record.access_token_jti = access_token_jti
            session_record.expires_at = new_expires
            session_record.last_accessed_at = now
            session_record.revoked_at = None
        else:
            session_record = UserSession(
                user_id=user.id,
                refresh_token_id=new_refresh.id,
                access_token_jti=access_token_jti,
                expires_at=new_expires,
            )
            self.session.add(session_record)
        self.session.commit()

        return access_token, new_raw, session_record

    def logout(self, refresh_token: str, user_id: uuid.UUID) -> None:
        digest = hashlib.sha256(refresh_token.encode()).hexdigest()
        record = self.session.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == digest,
                RefreshToken.user_id == user_id,
            )
        )
        if record:
            record.revoked_at = datetime.now(timezone.utc)
            self.session.add(record)
            session = self.session.scalar(
                select(UserSession).where(UserSession.refresh_token_id == record.id)
            )
            if session and session.revoked_at is None:
                session.revoked_at = datetime.now(timezone.utc)
                self.session.add(session)
            self.session.commit()

    def logout_refresh_token(self, refresh_token: str) -> uuid.UUID | None:
        digest = hashlib.sha256(refresh_token.encode()).hexdigest()
        user_id = self.session.scalar(
            select(RefreshToken.user_id).where(RefreshToken.token_hash == digest)
        )
        if user_id is not None:
            self.logout(refresh_token, user_id)
        return user_id

    def revoke_all_sessions(self, user_id: uuid.UUID) -> int:
        revoked_sessions = self.session_repo.revoke_for_user(user_id)
        self.refresh_repo.revoke_all_for_user(user_id)
        self.session.commit()
        return revoked_sessions

    def update_profile(self, user: User, full_name: str) -> User:
        normalized_name = full_name.strip()
        if not normalized_name:
            raise ValueError("Full name cannot be empty")
        user.full_name = normalized_name
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user

    def change_password(self, user: User, current_password: str, new_password: str) -> None:
        if not self.verify_password(current_password, user.password_hash):
            raise ValueError("Current password is incorrect")
        if self.verify_password(new_password, user.password_hash):
            raise ValueError("Choose a password different from the current password")
        user.password_hash = self.hash_password(new_password)
        self.session.add(user)
        self.session_repo.revoke_for_user(user.id)
        self.refresh_repo.revoke_all_for_user(user.id)
        self.session.commit()

    def delete_account(self, user: User, current_password: str) -> None:
        if not self.verify_password(current_password, user.password_hash):
            raise ValueError("Current password is incorrect")

        # Preserve shared workspace content and satisfy RESTRICT ownership references
        # before the user's private records are removed.
        admin_memberships = self.session.scalars(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.role == "org_admin",
            )
        ).all()
        for membership in admin_memberships:
            admin_count = self.session.scalar(
                select(func.count()).select_from(OrganizationMembership).join(
                    User, User.id == OrganizationMembership.user_id
                ).where(
                    OrganizationMembership.organization_id == membership.organization_id,
                    OrganizationMembership.role.in_(("org_admin", "super_admin")),
                    User.is_active.is_(True),
                )
            ) or 0
            if admin_count <= 1:
                raise ValueError("Transfer organization administrator access before deleting this account")

        replacement_by_organization: dict[uuid.UUID, uuid.UUID] = {}

        def replacement_admin(organization_id: uuid.UUID) -> uuid.UUID:
            replacement_id = replacement_by_organization.get(organization_id)
            if replacement_id:
                return replacement_id
            replacement_id = self.session.scalar(
                select(OrganizationMembership.user_id)
                .join(User, User.id == OrganizationMembership.user_id)
                .where(
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.role.in_(("org_admin", "super_admin")),
                    OrganizationMembership.user_id != user.id,
                    User.is_active.is_(True),
                )
                .order_by(OrganizationMembership.created_at)
                .limit(1)
            )
            if replacement_id is None:
                raise ValueError("Transfer organization administrator access before deleting this account")
            replacement_by_organization[organization_id] = replacement_id
            return replacement_id

        owned_organizations = self.session.scalars(
            select(Organization).where(Organization.created_by == user.id)
        ).all()
        for organization in owned_organizations:
            organization.created_by = replacement_admin(organization.id)

        owned_workspaces = self.session.scalars(
            select(Workspace).where(Workspace.created_by == user.id)
        ).all()
        for workspace in owned_workspaces:
            workspace.created_by = replacement_admin(workspace.organization_id)

        invitations = self.session.scalars(
            select(OrganizationInvitation).where(OrganizationInvitation.created_by == user.id)
        ).all()
        for invitation in invitations:
            invitation.created_by = replacement_admin(invitation.organization_id)

        workspaces = self.session.scalars(
            select(Workspace).where(Workspace.organization_id.in_(
                select(OrganizationMembership.organization_id).where(OrganizationMembership.user_id == user.id)
            ))
        ).all()
        workspace_by_id = {workspace.id: workspace for workspace in workspaces}
        shared_documents = self.session.scalars(
            select(Document).where(Document.owner_id == user.id, Document.workspace_id.is_not(None))
        ).all()
        for document in shared_documents:
            workspace = workspace_by_id.get(document.workspace_id)
            if workspace is None:
                workspace = self.session.get(Workspace, document.workspace_id)
            if workspace is None:
                continue
            replacement_id = replacement_admin(workspace.organization_id)
            document.owner_id = replacement_id
            self.session.execute(
                update(DocumentChunk)
                .where(DocumentChunk.document_id == document.id, DocumentChunk.owner_id == user.id)
                .values(owner_id=replacement_id)
            )

        shared_conversations = self.session.scalars(
            select(Conversation).where(Conversation.owner_id == user.id, Conversation.workspace_id.is_not(None))
        ).all()
        for conversation in shared_conversations:
            workspace = workspace_by_id.get(conversation.workspace_id) or self.session.get(Workspace, conversation.workspace_id)
            if workspace is None:
                continue
            conversation.owner_id = replacement_admin(workspace.organization_id)

        filenames = self.session.scalars(
            select(Document.stored_filename).where(
                Document.owner_id == user.id,
                Document.workspace_id.is_(None),
            )
        ).all()
        self.session.flush()
        from app.core.config import get_settings

        upload_dir = Path(get_settings().upload_dir)
        self.session.delete(user)
        self.session.commit()

        for filename in filenames:
            if Path(filename).name != filename:
                logger.error("Skipping an invalid stored filename during account deletion")
                continue
            path = upload_dir / filename
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Could not remove uploaded file after account deletion")

    # ------------------------------------------------------------------ email verification
    def _create_email_verification_token(self, user: User) -> str:
        raw = secrets.token_urlsafe(32)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(minutes=EMAIL_VERIFY_TTL_MINUTES)
        token = EmailVerificationToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=expires,
        )
        self.session.add(token)
        self.session.commit()
        return raw

    def create_email_verification_token(self, user: User) -> str:
        self.session.execute(
            update(EmailVerificationToken)
            .where(EmailVerificationToken.user_id == user.id, EmailVerificationToken.used_at.is_(None))
            .values(used_at=datetime.now(timezone.utc))
        )
        self.session.commit()
        return self._create_email_verification_token(user)

    def verify_email_token(self, token: str) -> User:
        digest = hashlib.sha256(token.encode()).hexdigest()
        record = self.session.scalar(
            select(EmailVerificationToken).where(EmailVerificationToken.token_hash == digest)
        )
        if not record:
            raise ValueError("Invalid verification token")
        if record.used_at is not None:
            raise ValueError("Verification token has already been used")
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("Verification token has expired")
        user = self.session.get(User, record.user_id)
        if not user:
            raise ValueError("User not found")
        record.used_at = datetime.now(timezone.utc)
        user.is_verified = True
        self.session.add(record)
        self.session.add(user)
        self.session.commit()
        return user

    def resend_email_verification(self, email: str) -> Optional[User]:
        normalized = email.lower()
        user = self.user_repo.get_by_email(normalized)
        if not user:
            return None
        if user.is_verified:
            raise ValueError("Email is already verified")
        self.create_email_verification_token(user)
        # Send verification email
        send_email(
            to_email=user.email,
            subject="DocuMind Email Verification",
            body_text=f"""\
Hi,

Welcome to DocuMind! Click the link below to verify your email address:

https://your-domain.com/auth/verify-email?token={self._create_email_verification_token(user)}

If you did not sign up for DocuMind, you can safely ignore this email.

--The DocuMind Team""",
        )
        return user

    # ------------------------------------------------------------------ password reset
    def _create_password_reset_token(self, user: User) -> str:
        raw = secrets.token_urlsafe(32)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(minutes=PASSWORD_RESET_TTL_MINUTES)
        token = PasswordResetToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=expires,
        )
        self.session.add(token)
        self.session.commit()
        return raw

    def create_password_reset_token(self, user: User) -> str:
        self.session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
            .values(used_at=datetime.now(timezone.utc))
        )
        self.session.commit()
        raw = self._create_password_reset_token(user)
        # Send password reset email
        send_email(
            to_email=user.email,
            subject="DocuMind Password Reset",
            body_text=f"""\
Hi,

You requested a password reset for your DocuMind account.

Click the link below to set a new password:

https://your-domain.com/auth/password-reset/confirm?token={raw}

If you did not request this reset, you can safely ignore this email.

--The DocuMind Team""",
        )
        return raw

    def verify_password_reset_token(self, token: str) -> User:
        digest = hashlib.sha256(token.encode()).hexdigest()
        record = self.session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == digest)
        )
        if not record:
            raise ValueError("Invalid reset token")
        if record.used_at is not None:
            raise ValueError("Reset token has already been used")
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("Reset token has expired")
        user = self.session.get(User, record.user_id)
        if not user:
            raise ValueError("User not found")
        return user

    def complete_password_reset(self, token: str, new_password: str) -> User:
        user = self.verify_password_reset_token(token)
        if self.verify_password(new_password, user.password_hash):
            raise ValueError("Choose a password different from the current password")
        user.password_hash = self.hash_password(new_password)
        record = self.session.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.token_hash == hashlib.sha256(token.encode()).hexdigest(),
            )
        )
        if record:
            record.used_at = datetime.now(timezone.utc)
            self.session.add(record)
        self.session_repo.revoke_for_user(user.id)
        self.refresh_repo.revoke_all_for_user(user.id)
        self.session.add(user)
        self.session.commit()
        return user

    # ------------------------------------------------------------------ MFA (TOTP, standard library)
    def _totp_generate_secret(self) -> str:
        return base64.b32encode(secrets.token_bytes(20)).decode("ascii")

    def _totp_provisioning_uri(self, email: str, secret: str) -> str:
        return (
            f"otpauth://totp/{MFA_ISSUER}:{email}"
            f"?secret={secret}&issuer={MFA_ISSUER}&digits={MFA_CODE_DIGITS}"
            f"&period={MFA_INTERVAL_SECONDS}"
        )

    def _totp_generate_code(self, secret: str, counter: int) -> str:
        key = base64.b32decode(secret, casefold=True)
        msg = struct.pack(">Q", counter)
        digest = hmac.new(key, msg, hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        binary = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
        return str(binary % 10**MFA_CODE_DIGITS).zfill(MFA_CODE_DIGITS)

    def _totp_current_counter(self) -> int:
        return int(datetime.now(timezone.utc).timestamp()) // MFA_INTERVAL_SECONDS

    def _totp_verify_code(self, secret: str, code: str) -> bool:
        counter = self._totp_current_counter()
        for offset in (-1, 0, 1):
            expected = self._totp_generate_code(secret, counter + offset)
            if hmac.compare_digest(expected, code):
                return True
        return False

    def mfa_setup(self, user: User) -> tuple[str, str]:
        secret = self._totp_generate_secret()
        user.mfa_secret = secret
        self.session.add(user)
        self.session.commit()
        return secret, self._totp_provisioning_uri(user.email, secret)

    def mfa_verify(self, user: User, code: str) -> bool:
        if not user.mfa_secret:
            return False
        if not self._totp_verify_code(user.mfa_secret, code):
            return False
        user.mfa_enabled = True
        self.session.add(user)
        self.session.commit()
        return True

    def mfa_disable(self, user: User, current_password: str) -> None:
        if not self.verify_password(current_password, user.password_hash):
            raise ValueError("Current password is incorrect")
        user.mfa_enabled = False
        user.mfa_secret = None
        self.session.add(user)
        self.session.commit()

    def mfa_required(self, user: User) -> bool:
        return bool(user.mfa_enabled and user.mfa_secret)

    def mfa_verify_code(self, user: User, code: str) -> bool:
        if not user.mfa_secret:
            return False
        return self._totp_verify_code(user.mfa_secret, code)

    # ------------------------------------------------------------------ notification preferences
    def get_notification_preferences(self, user_id: uuid.UUID):
        rows = self.session.scalars(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        ).all()
        existing = {row.channel: row.enabled for row in rows}
        return [
            {"channel": channel, "enabled": existing.get(channel, True)}
            for channel in DEFAULT_NOTIFICATION_CHANNELS
        ]

    def update_notification_preference(self, user_id: uuid.UUID, channel: str, enabled: bool) -> NotificationPreference:
        row = self.session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id,
                NotificationPreference.channel == channel,
            )
        )
        now = datetime.now(timezone.utc)
        if row:
            row.enabled = enabled
            row.updated_at = now
            self.session.add(row)
        else:
            row = NotificationPreference(user_id=user_id, channel=channel, enabled=enabled, created_at=now, updated_at=now)
            self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    # ------------------------------------------------------------------ retention policies
    def get_retention_policies(self, user_id: uuid.UUID):
        rows = self.session.scalars(
            select(RetentionPolicy).where(RetentionPolicy.user_id == user_id)
        ).all()
        return rows

    def create_retention_policy(self, user_id: uuid.UUID, document_type: str, retain_days: int, action: str) -> RetentionPolicy:
        row = self.session.scalar(
            select(RetentionPolicy).where(
                RetentionPolicy.user_id == user_id,
                RetentionPolicy.document_type == document_type,
            )
        )
        now = datetime.now(timezone.utc)
        if row:
            row.retain_days = retain_days
            row.action = action
            row.updated_at = now
            self.session.add(row)
        else:
            row = RetentionPolicy(
                user_id=user_id,
                document_type=document_type,
                retain_days=retain_days,
                action=action,
                created_at=now,
                updated_at=now,
            )
            self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    def update_retention_policy(
        self, user_id: uuid.UUID, document_type: str, retain_days: int | None, action: str | None
    ) -> RetentionPolicy:
        row = self.session.scalar(
            select(RetentionPolicy).where(
                RetentionPolicy.user_id == user_id,
                RetentionPolicy.document_type == document_type,
            )
        )
        if not row:
            raise ValueError("Retention policy not found")
        now = datetime.now(timezone.utc)
        if retain_days is not None:
            row.retain_days = retain_days
        if action is not None:
            row.action = action
        row.updated_at = now
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    def delete_retention_policy(self, user_id: uuid.UUID, document_type: str) -> None:
        row = self.session.scalar(
            select(RetentionPolicy).where(
                RetentionPolicy.user_id == user_id,
                RetentionPolicy.document_type == document_type,
            )
        )
        if not row:
            raise ValueError("Retention policy not found")
        self.session.delete(row)
        self.session.commit()

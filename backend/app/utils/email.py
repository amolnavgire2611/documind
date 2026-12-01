# Author: Amol Navgire
"""Utility to send email notifications via SMTP or log fallback."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_email(
    *,
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
) -> None:
    """Send an email address.

    If ``SMTP_HOST`` is not configured the message is logged and no
    network I/O is performed.  This keeps the development environment
    functional without a mail broker.
    """
    settings = get_settings()
    smtp_host = settings.smtp_host.strip()
    smtp_port = settings.smtp_port
    smtp_user = settings.smtp_user.strip() or None
    smtp_password = settings.smtp_password.strip() or None
    smtp_tls = settings.smtp_tls

    if not smtp_host:
        logger.info(
            "SMTP not configured; email to %s subject=%s will be logged",
            to_email,
            subject,
        )
        logger.debug("Would send email:\n%s", body_text)
        return

    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    try:
        if smtp_tls:
            context = smtplib.SMTP_TLS(smtp_host, smtp_port)
        else:
            context = smtplib.SMTP(smtp_host, smtp_port)
        if smtp_user:
            context.login(smtp_user, smtp_password)
        context.send_message(msg)
        context.quit()
        logger.info("Email sent to %s", to_email)
    except Exception as exc:  # pragma: no cover
        logger.error("Failed to send email to %s: %s", to_email, exc)


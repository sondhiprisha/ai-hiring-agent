"""
Email over SMTP (used by step 6 interview invites and step 8 offer letters).

Gmail: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, and SMTP_PASSWORD must be a
16-character App Password (Google Account > Security > App passwords), NOT your
normal Gmail password.

If SMTP is not configured, messages are saved to data/outbox/*.eml (dry run).
"""
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from core import config


def build_message(to: str, subject: str, body: str,
                  attachments: list[tuple[str, bytes, str]] | None = None) -> EmailMessage:
    """attachments = [(filename, bytes, mime_type), ...]"""
    msg = EmailMessage()
    msg["From"] = config.SMTP_FROM or "hr@example.com"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    for filename, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return msg


def send_email(to: str, subject: str, body: str,
               attachments: list[tuple[str, bytes, str]] | None = None) -> str:
    """Returns a human-readable result string. Raises on real SMTP failure."""
    if not to or "@" not in to:
        raise ValueError(f"Invalid recipient email: {to!r}")
    msg = build_message(to, subject, body, attachments)

    if config.EMAIL_DRY_RUN:
        safe = re.sub(r"[^A-Za-z0-9]+", "_", f"{to}_{subject}")[:80]
        path = Path(config.OUTBOX_DIR) / f"{datetime.now():%Y%m%d_%H%M%S}_{safe}.eml"
        path.write_bytes(bytes(msg))
        return f"DRY RUN (SMTP not configured): saved to {path.name}"

    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, context=context, timeout=30) as s:
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as s:
            s.starttls(context=context)
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    return f"Sent to {to}"

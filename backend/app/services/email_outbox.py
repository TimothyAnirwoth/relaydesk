import base64
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from cryptography.fernet import Fernet

from app.core.config import settings

from app.models.email_outbox import EmailOutbox

logger = logging.getLogger(__name__)


def _cipher() -> Fernet:
    configured = settings.outbox_encryption_key.get_secret_value()
    if configured:
        key = configured.encode("ascii")
    else:
        # Development fallback only. Production startup requires a separate key.
        digest = hashlib.sha256(
            settings.auth_secret_key.get_secret_value().encode("utf-8")
        ).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_email_body(body: str) -> str:
    return _cipher().encrypt(body.encode("utf-8")).decode("ascii")


def decrypt_email_body(encrypted_body: str) -> str:
    return _cipher().decrypt(encrypted_body.encode("ascii")).decode("utf-8")


async def enqueue_email(
    session: AsyncSession,
    recipient: str,
    subject: str,
    body: str,
) -> UUID:
    """Persist an email in the same transaction as the business event."""
    message = EmailOutbox(
        recipient=recipient, subject=subject, body=encrypt_email_body(body)
    )
    session.add(message)
    await session.flush()
    return message.id


async def deliver_one_email(session_factory) -> bool:
    """Claim and deliver one message; row locking allows multiple worker replicas."""
    now = datetime.now(timezone.utc)
    stale_lock = now - timedelta(minutes=5)
    async with session_factory() as session:
        statement = (
            select(EmailOutbox)
            .where(
                or_(
                    and_(
                        EmailOutbox.status.in_(["pending", "failed"]),
                        EmailOutbox.available_at <= now,
                        EmailOutbox.attempts < 8,
                    ),
                    and_(
                        EmailOutbox.status == "sending",
                        EmailOutbox.locked_at < stale_lock,
                    ),
                )
            )
            .order_by(EmailOutbox.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        message = await session.scalar(statement)
        if message is None:
            return False
        if message.status == "sending" and message.attempts >= 8:
            message.status = "dead"
            message.locked_at = None
            message.last_error = "Worker lease expired after maximum delivery attempts"
            await session.commit()
            return True
        body = decrypt_email_body(message.body)
        message.status = "sending"
        message.locked_at = now
        message.attempts += 1
        await session.commit()
        message_id = message.id
        recipient, subject = message.recipient, message.subject

    try:
        from app.services.email import send_email

        await send_email(recipient, subject, body)
    except Exception as exc:
        logger.exception("Email outbox delivery failed for message %s", message_id)
        async with session_factory() as session:
            message = await session.get(EmailOutbox, message_id)
            if message is not None:
                message.status = "dead" if message.attempts >= 8 else "failed"
                message.available_at = datetime.now(timezone.utc) + timedelta(
                    seconds=min(2 ** message.attempts * 30, 3600)
                )
                message.locked_at = None
                message.last_error = str(exc)[:4000]
                await session.commit()
        return True

    async with session_factory() as session:
        message = await session.get(EmailOutbox, message_id)
        if message is not None:
            message.status = "sent"
            message.sent_at = datetime.now(timezone.utc)
            message.locked_at = None
            message.last_error = None
            await session.commit()
    return True

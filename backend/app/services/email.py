import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _deliver_email(recipient: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    if settings.smtp_use_ssl:
        with smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=15,
        ) as server:
            _authenticate_and_send(server, message)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            if settings.smtp_starttls:
                server.starttls()
            _authenticate_and_send(server, message)


def _authenticate_and_send(server: smtplib.SMTP, message: EmailMessage) -> None:
    username = settings.smtp_username
    password = settings.smtp_password.get_secret_value()
    if username:
        server.login(username, password)
    server.send_message(message)


async def send_email(recipient: str, subject: str, body: str) -> None:
    """Send one plain-text email; safely skip when SMTP is not configured."""
    if not settings.smtp_host:
        logger.info("Email skipped because SMTP_HOST is not configured: %s", subject)
        return
    try:
        await asyncio.to_thread(_deliver_email, recipient, subject, body)
    except (OSError, smtplib.SMTPException):
        # Notification delivery must not turn a successfully saved ticket into an API error.
        logger.exception("Could not deliver RelayDesk notification to %s", recipient)

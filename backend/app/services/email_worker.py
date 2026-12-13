import asyncio
import logging

from app.core.config import settings
from app.db.session import SessionFactory
from app.services.email_outbox import deliver_one_email

logger = logging.getLogger(__name__)


async def run_email_worker() -> None:
    """Poll the durable outbox; safe to run in multiple API replicas."""
    while True:
        try:
            delivered = await deliver_one_email(SessionFactory)
            if not delivered:
                await asyncio.sleep(settings.email_poll_interval_seconds)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Email outbox worker iteration failed")
            await asyncio.sleep(settings.email_poll_interval_seconds)

import hashlib
import secrets
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import limiter
from app.db.session import get_db_session
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.ticket import Ticket, TicketEvent, TicketMessage
from app.models.user import User
from app.services.email import send_email
from app.schemas.tickets import (
    CustomerMessageCreate,
    CustomerTicketCreate,
    CustomerTicketCreated,
    CustomerTicketResponse,
    MessageResponse,
)

router = APIRouter(prefix="/public", tags=["customer portal"])


async def staff_notification_emails(
    session: AsyncSession,
    organization_id: UUID,
    assigned_to_id: UUID | None = None,
) -> list[str]:
    conditions = [OrganizationMembership.role.in_(["owner", "admin"])]
    if assigned_to_id is not None:
        conditions.append(OrganizationMembership.user_id == assigned_to_id)
    result = await session.scalars(
        select(User.email)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == organization_id,
            or_(*conditions),
            User.is_active.is_(True),
        )
        .distinct()
    )
    return list(result.all())


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def get_customer_ticket(
    session: AsyncSession,
    ticket_id: UUID,
    access_token: str | None,
) -> Ticket:
    if not access_token:
        raise HTTPException(status_code=401, detail="A ticket access token is required")
    ticket = await session.scalar(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.access_token_hash == token_hash(access_token),
        )
    )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.post(
    "/organizations/{organization_slug}/tickets",
    response_model=CustomerTicketCreated,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
async def submit_customer_ticket(
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    organization_slug: str,
    payload: CustomerTicketCreate,
    session: AsyncSession = Depends(get_db_session),
) -> CustomerTicketCreated:
    if payload.website.strip():
        raise HTTPException(status_code=422, detail="Unable to process request")
    organization = await session.scalar(
        select(Organization).where(Organization.slug == organization_slug)
    )
    if organization is None:
        raise HTTPException(status_code=404, detail="Organisation not found")
    owner = await session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization.id,
            OrganizationMembership.role == "owner",
        )
    )
    if owner is None:
        raise HTTPException(status_code=409, detail="This workspace cannot receive requests")
    raw_token = secrets.token_urlsafe(32)
    ticket = Ticket(
        organization_id=organization.id,
        created_by_id=owner.user_id,
        requester_name=payload.requester_name,
        requester_email=str(payload.requester_email).lower(),
        access_token_hash=token_hash(raw_token),
        subject=payload.subject,
        description=payload.description,
    )
    session.add(ticket)
    await session.flush()
    session.add(
        TicketEvent(
            organization_id=organization.id,
            ticket_id=ticket.id,
            actor_id=owner.user_id,
            event_type="customer_ticket_submitted",
            details="Customer submitted a request",
        )
    )
    await session.commit()
    await session.refresh(ticket)
    recipients = await staff_notification_emails(session, organization.id)
    email_body = (
        f"A new customer request was submitted to {organization.name}.\n\n"
        f"Ticket: {ticket.id}\nSubject: {ticket.subject}\n"
        f"From: {ticket.requester_name} <{ticket.requester_email}>\n\n"
        f"{ticket.description}\n\nOpen RelayDesk to review and assign this request."
    )
    for recipient in recipients:
        background_tasks.add_task(
            send_email, recipient, f"New support request: {ticket.subject}", email_body
        )
    return CustomerTicketCreated(
        id=ticket.id,
        subject=ticket.subject,
        description=ticket.description,
        status=ticket.status,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        access_token=raw_token,
    )


@router.get("/tickets/{ticket_id}", response_model=CustomerTicketResponse)
async def track_customer_ticket(
    ticket_id: UUID,
    x_ticket_access_token: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> Ticket:
    ticket = await get_customer_ticket(session, ticket_id, x_ticket_access_token)
    return ticket


@router.get("/tickets/{ticket_id}/messages", response_model=list[MessageResponse])
async def list_customer_messages(
    ticket_id: UUID,
    x_ticket_access_token: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> list[TicketMessage]:
    ticket = await get_customer_ticket(session, ticket_id, x_ticket_access_token)
    result = await session.scalars(
        select(TicketMessage)
        .where(
            TicketMessage.organization_id == ticket.organization_id,
            TicketMessage.ticket_id == ticket.id,
            TicketMessage.visibility == "public",
        )
        .order_by(TicketMessage.created_at.asc())
    )
    return list(result.all())


@router.post(
    "/tickets/{ticket_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def reply_to_customer_ticket(
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    ticket_id: UUID,
    payload: CustomerMessageCreate,
    x_ticket_access_token: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> TicketMessage:
    ticket = await get_customer_ticket(session, ticket_id, x_ticket_access_token)
    if ticket.status in {"resolved", "closed"}:
        raise HTTPException(status_code=409, detail="This ticket is no longer accepting replies")
    message = TicketMessage(
        organization_id=ticket.organization_id,
        ticket_id=ticket.id,
        author_id=None,
        author_name=ticket.requester_name or "Customer",
        author_email=ticket.requester_email,
        body=payload.body,
        visibility="public",
    )
    session.add(message)
    owner = await session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == ticket.organization_id,
            OrganizationMembership.role == "owner",
        )
    )
    if owner is not None:
        session.add(
            TicketEvent(
                organization_id=ticket.organization_id,
                ticket_id=ticket.id,
                actor_id=owner.user_id,
                event_type="customer_reply_added",
                details="Customer replied to the request",
            )
        )
    await session.commit()
    await session.refresh(message)
    recipients = await staff_notification_emails(
        session, ticket.organization_id, ticket.assigned_to_id
    )
    email_body = (
        f"The customer replied to ticket {ticket.id}: {ticket.subject}\n\n"
        f"{message.body}\n\nOpen RelayDesk to respond."
    )
    for recipient in recipients:
        background_tasks.add_task(
            send_email, recipient, f"Customer replied: {ticket.subject}", email_body
        )
    return message

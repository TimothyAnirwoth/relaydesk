from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_organization_membership
from app.db.session import get_db_session
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.ticket import Ticket, TicketEvent, TicketMessage
from app.models.user import User
from app.services.email import send_email
from app.schemas.tickets import (
    MessageCreate,
    MessageResponse,
    TicketCreate,
    TicketEventResponse,
    TicketResponse,
    TicketStatus,
    TicketUpdate,
)

router = APIRouter(
    prefix="/organizations/{organization_id}/tickets",
    tags=["tickets"],
)


async def get_scoped_ticket(
    session: AsyncSession, organization_id: UUID, ticket_id: UUID
) -> Ticket:
    ticket = await session.scalar(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == organization_id,
        )
    )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def add_event(
    session: AsyncSession,
    organization_id: UUID,
    ticket_id: UUID,
    actor_id: UUID,
    event_type: str,
    details: str = "",
) -> None:
    session.add(
        TicketEvent(
            organization_id=organization_id,
            ticket_id=ticket_id,
            actor_id=actor_id,
            event_type=event_type,
            details=details,
        )
    )


@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    organization_id: UUID,
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> Ticket:
    ticket = Ticket(
        organization_id=organization_id,
        created_by_id=current_user.id,
        requester_name=None,
        requester_email=None,
        subject=payload.subject,
        description=payload.description,
        priority=payload.priority,
    )
    session.add(ticket)
    await session.flush()
    add_event(session, organization_id, ticket.id, current_user.id, "ticket_created")
    await session.commit()
    await session.refresh(ticket)
    if (
        "assigned_to_id" in changes
        and ticket.assigned_to_id is not None
        and ticket.assigned_to_id != previous_assignee_id
    ):
        assignee = await session.scalar(
            select(User).where(User.id == ticket.assigned_to_id, User.is_active.is_(True))
        )
        organization = await session.get(Organization, organization_id)
        if assignee is not None:
            background_tasks.add_task(
                send_email,
                assignee.email,
                f"Ticket assigned to you: {ticket.subject}",
                (
                    f"You have been assigned ticket {ticket.id} in "
                    f"{organization.name if organization else 'your workspace'}.\n\n"
                    f"Subject: {ticket.subject}\n\n"
                    "Open RelayDesk to review the request."
                ),
            )
    return ticket


@router.get("", response_model=list[TicketResponse])
async def list_tickets(
    organization_id: UUID,
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> list[Ticket]:
    statement = select(Ticket).where(Ticket.organization_id == organization_id)
    if status_filter is not None:
        statement = statement.where(Ticket.status == status_filter)
    statement = statement.order_by(Ticket.created_at.desc()).limit(limit).offset(offset)
    result = await session.scalars(statement)
    return list(result.all())


@router.get("/{ticket_id}", response_model=TicketResponse)
async def retrieve_ticket(
    organization_id: UUID,
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> Ticket:
    return await get_scoped_ticket(session, organization_id, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    organization_id: UUID,
    ticket_id: UUID,
    payload: TicketUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> Ticket:
    ticket = await get_scoped_ticket(session, organization_id, ticket_id)
    changes = payload.model_dump(exclude_unset=True)
    previous_assignee_id = ticket.assigned_to_id

    if "assigned_to_id" in changes:
        if membership.role not in {"owner", "admin"}:
            raise HTTPException(status_code=403, detail="Only owners and admins can assign tickets")
        assignee_id = changes["assigned_to_id"]
        if assignee_id is not None:
            assignee = await session.scalar(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.user_id == assignee_id,
                )
            )
            if assignee is None:
                raise HTTPException(
                    status_code=422,
                    detail="Assignee must belong to this organisation",
                )

    for field, value in changes.items():
        old_value = getattr(ticket, field)
        if old_value != value:
            setattr(ticket, field, value)
            add_event(
                session,
                organization_id,
                ticket.id,
                current_user.id,
                f"{field}_changed",
                f"{old_value or 'unassigned'} -> {value or 'unassigned'}",
            )

    await session.commit()
    await session.refresh(ticket)
    return ticket


@router.post("/{ticket_id}/messages", response_model=MessageResponse, status_code=201)
async def add_ticket_message(
    organization_id: UUID,
    ticket_id: UUID,
    payload: MessageCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> TicketMessage:
    ticket = await get_scoped_ticket(session, organization_id, ticket_id)
    message = TicketMessage(
        organization_id=organization_id,
        ticket_id=ticket.id,
        author_id=current_user.id,
        body=payload.body,
        visibility=payload.visibility,
    )
    session.add(message)
    add_event(
        session,
        organization_id,
        ticket.id,
        current_user.id,
        "internal_note_added" if payload.visibility == "internal" else "reply_added",
    )
    await session.commit()
    await session.refresh(message)
    if payload.visibility == "public" and ticket.requester_email:
        background_tasks.add_task(
            send_email,
            ticket.requester_email,
            f"New reply to your support request: {ticket.subject}",
            (
                f"{current_user.full_name} replied to your support request "
                f"(ticket {ticket.id}).\n\n{message.body}\n\n"
                "Use your saved ticket ID and access token to view the conversation."
            ),
        )
    return message


@router.get("/{ticket_id}/messages", response_model=list[MessageResponse])
async def list_ticket_messages(
    organization_id: UUID,
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> list[TicketMessage]:
    await get_scoped_ticket(session, organization_id, ticket_id)
    result = await session.scalars(
        select(TicketMessage)
        .where(
            TicketMessage.organization_id == organization_id,
            TicketMessage.ticket_id == ticket_id,
        )
        .order_by(TicketMessage.created_at.asc())
    )
    return list(result.all())


@router.get("/{ticket_id}/events", response_model=list[TicketEventResponse])
async def list_ticket_events(
    organization_id: UUID,
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> list[TicketEvent]:
    await get_scoped_ticket(session, organization_id, ticket_id)
    result = await session.scalars(
        select(TicketEvent)
        .where(
            TicketEvent.organization_id == organization_id,
            TicketEvent.ticket_id == ticket_id,
        )
        .order_by(TicketEvent.created_at.asc())
    )
    return list(result.all())

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

TicketStatus = Literal["open", "in_progress", "waiting", "resolved", "closed"]
TicketPriority = Literal["low", "normal", "high", "urgent"]
MessageVisibility = Literal["public", "internal"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class CustomerTicketCreate(BaseModel):
    requester_name: ShortText = Field(max_length=160)
    requester_email: EmailStr
    website: str = Field(default="", max_length=200)
    subject: ShortText = Field(max_length=200)
    description: MessageText


class CustomerMessageCreate(BaseModel):
    body: MessageText


class CustomerTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject: str
    description: str
    status: TicketStatus
    created_at: datetime
    updated_at: datetime


class CustomerTicketCreated(CustomerTicketResponse):
    access_token: str


class TicketCreate(BaseModel):
    subject: ShortText = Field(max_length=200)
    description: MessageText
    priority: TicketPriority = "normal"


class TicketUpdate(BaseModel):
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assigned_to_id: UUID | None = None


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    created_by_id: UUID
    requester_name: str | None = None
    requester_email: str | None = None
    assigned_to_id: UUID | None
    subject: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    body: MessageText
    visibility: MessageVisibility = "public"


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    author_id: UUID | None
    author_name: str | None = None
    author_email: str | None = None
    body: str
    visibility: MessageVisibility
    created_at: datetime


class TicketEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    actor_id: UUID
    event_type: str
    details: str
    created_at: datetime

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_organization_membership
from app.db.session import get_db_session
from app.models.membership import OrganizationMembership
from app.models.user import User

router = APIRouter(prefix="/organizations/{organization_id}/members", tags=["team"])


class OrganizationMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    full_name: str
    email: str
    role: str


@router.get("", response_model=list[OrganizationMemberResponse])
async def list_organization_members(
    organization_id: UUID,
    membership: OrganizationMembership = Depends(get_organization_membership),
    session: AsyncSession = Depends(get_db_session),
) -> list[OrganizationMemberResponse]:
    statement = (
        select(
            OrganizationMembership.user_id,
            User.full_name,
            User.email,
            OrganizationMembership.role,
        )
        .join(User, User.id == OrganizationMembership.user_id)
        .where(OrganizationMembership.organization_id == organization_id)
        .order_by(OrganizationMembership.role, User.full_name)
    )
    rows = (await session.execute(statement)).all()
    return [OrganizationMemberResponse(**row._asdict()) for row in rows]

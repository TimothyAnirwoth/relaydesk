import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db_session
from app.models.auth_token import AuthToken
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    EmailRequest,
    EmailTokenRequest,
    LoginRequest,
    OrganizationResponse,
    PasswordResetRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.email_outbox import enqueue_email

router = APIRouter(prefix="/auth", tags=["authentication"])


def digest_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def issue_account_token(
    session: AsyncSession,
    user: User,
    purpose: str,
    expires_in: timedelta,
) -> str:
    now = datetime.now(timezone.utc)
    previous = await session.scalars(
        select(AuthToken).where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
    )
    for item in previous:
        item.used_at = now
    raw_token = secrets.token_urlsafe(32)
    session.add(
        AuthToken(
            user_id=user.id,
            token_hash=digest_token(raw_token),
            purpose=purpose,
            expires_at=now + expires_in,
        )
    )
    return raw_token


async def send_verification_email(session: AsyncSession, user: User) -> None:
    token = await issue_account_token(
        session, user, "email_verification", timedelta(hours=24)
    )
    link = f"{settings.frontend_base_url.rstrip('/')}/verify-email?token={token}"
    await enqueue_email(
        session,
        user.email,
        "Verify your RelayDesk email address",
        (
            f"Hello {user.full_name},\n\n"
            f"Verify your email address using this link (valid for 24 hours):\n{link}\n\n"
            "If you did not create this account, you can ignore this email."
        ),
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user and create their first organisation",
)
@limiter.limit("5/minute")
async def register(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    email = str(payload.email).strip().lower()
    existing_user = await session.scalar(select(User).where(User.email == email))
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        email_verified_at=None if settings.require_email_verification else datetime.now(timezone.utc),
    )
    organization = Organization(
        name=payload.organization_name.strip(),
        slug=f"org-{uuid4().hex[:12]}",
    )
    session.add_all([user, organization])

    try:
        await session.flush()
        session.add(
            OrganizationMembership(
                user_id=user.id,
                organization_id=organization.id,
                role="owner",
            )
        )
        if settings.require_email_verification:
            await send_verification_email(session, user)
        await session.commit()
        await session.refresh(user)
        await session.refresh(organization)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account or organisation with these details already exists",
        ) from None

    return AuthResponse(
        access_token=(
            None if settings.require_email_verification else create_access_token(user.id)
        ),
        user=UserResponse.model_validate(user),
        organization=OrganizationResponse.model_validate(organization),
    )


@router.post("/login", response_model=AuthResponse, summary="Log in with email and password")
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    email = str(payload.email).strip().lower()
    user = await session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is inactive")
    if settings.require_email_verification and user.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Please verify your email before signing in")

    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/verify-email", summary="Verify an email address")
@limiter.limit("10/minute")
async def verify_email(
    request: Request,
    response: Response,
    payload: EmailTokenRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = await session.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == digest_token(payload.token),
            AuthToken.purpose == "email_verification",
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
    )
    if token is None:
        raise HTTPException(status_code=400, detail="This verification link is invalid or expired")
    user = await session.get(User, token.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="This verification link is invalid or expired")
    token.used_at = now
    user.email_verified_at = now
    await session.commit()
    return {"message": "Email address verified. You can now sign in."}


@router.post("/resend-verification", summary="Send another verification email")
@limiter.limit("5/minute")
async def resend_verification(
    request: Request,
    response: Response,
    payload: EmailRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    user = await session.scalar(
        select(User).where(User.email == str(payload.email).strip().lower())
    )
    if user is not None and user.email_verified_at is None:
        await send_verification_email(session, user)
        await session.commit()
    return {"message": "If the account needs verification, an email will be sent."}


@router.post("/forgot-password", summary="Request a password reset")
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    response: Response,
    payload: EmailRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    user = await session.scalar(
        select(User).where(
            User.email == str(payload.email).strip().lower(),
            User.is_active.is_(True),
        )
    )
    if user is not None:
        token = await issue_account_token(
            session, user, "password_reset", timedelta(hours=1)
        )
        link = f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={token}"
        await enqueue_email(
            session,
            user.email,
            "Reset your RelayDesk password",
            (
                f"Hello {user.full_name},\n\n"
                f"Use this link to choose a new password (valid for one hour):\n{link}\n\n"
                "If you did not request this, you can ignore this email."
            ),
        )
        await session.commit()
    return {"message": "If an account exists for that email, a reset link will be sent."}


@router.post("/reset-password", summary="Set a new password")
@limiter.limit("10/minute")
async def reset_password(
    request: Request,
    response: Response,
    payload: PasswordResetRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = await session.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == digest_token(payload.token),
            AuthToken.purpose == "password_reset",
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
    )
    if token is None:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired")
    user = await session.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired")
    token.used_at = now
    user.password_hash = hash_password(payload.new_password)
    other_tokens = await session.scalars(
        select(AuthToken).where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == "password_reset",
            AuthToken.used_at.is_(None),
        )
    )
    for item in other_tokens:
        item.used_at = now
    await session.commit()
    return {"message": "Password updated. You can now sign in."}


@router.get("/me", response_model=UserResponse, summary="Get the authenticated user")
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.get(
    "/organizations",
    response_model=list[OrganizationResponse],
    summary="List organisations the authenticated user belongs to",
)
async def list_my_organizations(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[OrganizationResponse]:
    statement = (
        select(Organization)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Organization.id)
        .where(OrganizationMembership.user_id == current_user.id)
        .order_by(Organization.name)
    )
    organizations = (await session.scalars(statement)).all()
    return [OrganizationResponse.model_validate(item) for item in organizations]

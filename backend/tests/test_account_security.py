from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.main import app
from app.models.auth_token import AuthToken
from app.models.email_outbox import EmailOutbox
from app.models.user import User


async def register(client, email="account-security@example.com"):
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Account Security",
            "email": email,
            "password": "original-password-123",
            "organization_name": "Security Workspace",
        },
    )
    assert response.status_code == 201
    return response.json()


async def latest_email_body():
    async with app.state.test_session_factory() as session:
        message = await session.scalar(
            select(EmailOutbox).order_by(EmailOutbox.created_at.desc())
        )
        return message.body if message else ""


def token_from_email(body: str) -> str:
    for word in body.split():
        if "token=" in word:
            return parse_qs(urlparse(word.strip()).query)["token"][0]
    raise AssertionError("No token found in email content")


async def test_email_verification_is_required_when_enabled(client, monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "require_email_verification", True)
    account = await register(client)
    assert account["access_token"] is None

    login = await client.post(
        "/auth/login",
        json={"email": "account-security@example.com", "password": "original-password-123"},
    )
    assert login.status_code == 403

    token = token_from_email(await latest_email_body())
    verified = await client.post("/auth/verify-email", json={"token": token})
    assert verified.status_code == 200

    login = await client.post(
        "/auth/login",
        json={"email": "account-security@example.com", "password": "original-password-123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


async def test_email_verification_token_is_one_time(client, monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "require_email_verification", True)
    await register(client)
    token = token_from_email(await latest_email_body())

    first = await client.post("/auth/verify-email", json={"token": token})
    second = await client.post("/auth/verify-email", json={"token": token})
    assert first.status_code == 200
    assert second.status_code == 400


async def test_password_reset_changes_password_and_token_is_one_time(client):
    await register(client)
    requested = await client.post(
        "/auth/forgot-password",
        json={"email": "account-security@example.com"},
    )
    assert requested.status_code == 200
    token = token_from_email(await latest_email_body())

    reset = await client.post(
        "/auth/reset-password",
        json={"token": token, "new_password": "new-password-456"},
    )
    assert reset.status_code == 200

    old_login = await client.post(
        "/auth/login",
        json={"email": "account-security@example.com", "password": "original-password-123"},
    )
    new_login = await client.post(
        "/auth/login",
        json={"email": "account-security@example.com", "password": "new-password-456"},
    )
    replay = await client.post(
        "/auth/reset-password",
        json={"token": token, "new_password": "another-password-789"},
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200
    assert replay.status_code == 400


async def test_forgot_password_does_not_disclose_unknown_accounts(client):
    response = await client.post(
        "/auth/forgot-password",
        json={"email": "unknown-address@example.com"},
    )
    assert response.status_code == 200
    assert "If an account exists" in response.json()["message"]
    assert await latest_email_body() == ""

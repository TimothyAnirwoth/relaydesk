import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def register_user(client: AsyncClient) -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Timothy Anirwoth",
            "email": "timothy@example.com",
            "password": "correct-horse-battery",
            "organization_name": "Acme Support",
        },
    )
    return response


async def test_user_can_list_their_organisations(client: AsyncClient) -> None:
    account = (await register_user(client)).json()
    headers = {"Authorization": f"Bearer {account['access_token']}"}

    response = await client.get("/auth/organizations", headers=headers)

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": account["organization"]["id"],
            "name": "Acme Support",
            "slug": account["organization"]["slug"],
        }
    ]


async def test_organisation_list_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/auth/organizations")

    assert response.status_code == 401


async def test_register_creates_owner_and_returns_access_token(client: AsyncClient) -> None:
    response = await register_user(client)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "timothy@example.com"
    assert body["organization"]["name"] == "Acme Support"
    assert body["access_token"]

    me = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


async def test_registration_rejects_duplicate_email(client: AsyncClient) -> None:
    first = await register_user(client)
    second = await register_user(client)

    assert first.status_code == 201
    assert second.status_code == 409


async def test_login_returns_access_token(client: AsyncClient) -> None:
    await register_user(client)

    response = await client.post(
        "/auth/login",
        json={"email": "TIMOTHY@example.com", "password": "correct-horse-battery"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "timothy@example.com"
    assert response.json()["access_token"]


async def test_login_rejects_incorrect_password(client: AsyncClient) -> None:
    await register_user(client)

    response = await client.post(
        "/auth/login",
        json={"email": "timothy@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401


async def test_me_requires_valid_bearer_token(client: AsyncClient) -> None:
    missing = await client.get("/auth/me")
    invalid = await client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401

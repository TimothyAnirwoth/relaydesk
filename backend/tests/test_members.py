from httpx import AsyncClient


async def register(client: AsyncClient, email: str, organization_name: str) -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Workspace Owner",
            "email": email,
            "password": "correct-horse-battery",
            "organization_name": organization_name,
        },
    )
    assert response.status_code == 201
    return response.json()


async def test_member_can_view_organisation_directory(client: AsyncClient) -> None:
    account = await register(client, "owner@example.com", "Example Workspace")
    organization_id = account["organization"]["id"]
    headers = {"Authorization": f"Bearer {account['access_token']}"}

    response = await client.get(
        f"/organizations/{organization_id}/members",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "user_id": account["user"]["id"],
            "full_name": "Workspace Owner",
            "email": "owner@example.com",
            "role": "owner",
        }
    ]


async def test_non_member_cannot_view_another_organisation_directory(
    client: AsyncClient,
) -> None:
    first = await register(client, "first@example.com", "First Workspace")
    second = await register(client, "second@example.com", "Second Workspace")
    headers = {"Authorization": f"Bearer {second['access_token']}"}

    response = await client.get(
        f"/organizations/{first['organization']['id']}/members",
        headers=headers,
    )

    assert response.status_code == 404

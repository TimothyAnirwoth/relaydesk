from httpx import AsyncClient


async def create_account(client: AsyncClient, email: str, org_name: str) -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Support Owner",
            "email": email,
            "password": "correct-horse-battery",
            "organization_name": org_name,
        },
    )
    assert response.status_code == 201
    return response.json()


async def test_member_can_create_list_update_and_reply_to_ticket(client: AsyncClient) -> None:
    account = await create_account(client, "owner-one@example.com", "Northwind Support")
    organization_id = account["organization"]["id"]
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    base_url = f"/organizations/{organization_id}/tickets"

    created = await client.post(
        base_url,
        headers=headers,
        json={
            "subject": "Cannot access my account",
            "description": "Password reset link does not arrive.",
            "priority": "high",
        },
    )
    assert created.status_code == 201
    ticket = created.json()
    assert ticket["status"] == "open"
    assert ticket["priority"] == "high"
    ticket_id = ticket["id"]

    listed = await client.get(base_url, headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = await client.patch(
        f"{base_url}/{ticket_id}",
        headers=headers,
        json={"status": "in_progress"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"

    reply = await client.post(
        f"{base_url}/{ticket_id}/messages",
        headers=headers,
        json={"body": "We are looking into this.", "visibility": "public"},
    )
    assert reply.status_code == 201
    assert reply.json()["visibility"] == "public"

    note = await client.post(
        f"{base_url}/{ticket_id}/messages",
        headers=headers,
        json={"body": "Check the email provider logs.", "visibility": "internal"},
    )
    assert note.status_code == 201
    messages = await client.get(f"{base_url}/{ticket_id}/messages", headers=headers)
    assert messages.status_code == 200
    assert [message["visibility"] for message in messages.json()] == ["public", "internal"]

    events = await client.get(f"{base_url}/{ticket_id}/events", headers=headers)
    assert events.status_code == 200
    assert any(event["event_type"] == "ticket_created" for event in events.json())
    assert any(event["event_type"] == "status_changed" for event in events.json())


async def test_ticket_routes_require_authentication(client: AsyncClient) -> None:
    response = await client.get(
        "/organizations/00000000-0000-0000-0000-000000000001/tickets"
    )
    assert response.status_code == 401


async def test_other_organisation_member_cannot_access_tickets(
    client: AsyncClient,
) -> None:
    first = await create_account(client, "first-owner@example.com", "First Workspace")
    second = await create_account(client, "second-owner@example.com", "Second Workspace")

    first_headers = {"Authorization": f"Bearer {first['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second['access_token']}"}
    first_url = f"/organizations/{first['organization']['id']}/tickets"

    created = await client.post(
        first_url,
        headers=first_headers,
        json={"subject": "Private ticket", "description": "Organisation-specific content"},
    )
    assert created.status_code == 201

    denied_list = await client.get(first_url, headers=second_headers)
    denied_detail = await client.get(
        f"{first_url}/{created.json()['id']}",
        headers=second_headers,
    )
    assert denied_list.status_code == 404
    assert denied_detail.status_code == 404


async def test_ticket_cannot_be_retrieved_through_another_org_scope(
    client: AsyncClient,
) -> None:
    first = await create_account(client, "first@example.com", "First Workspace")
    second = await create_account(client, "second@example.com", "Second Workspace")
    first_headers = {"Authorization": f"Bearer {first['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second['access_token']}"}

    created = await client.post(
        f"/organizations/{first['organization']['id']}/tickets",
        headers=first_headers,
        json={"subject": "Billing issue", "description": "Invoice is incorrect"},
    )
    response = await client.get(
        f"/organizations/{second['organization']['id']}/tickets/{created.json()['id']}",
        headers=second_headers,
    )
    assert response.status_code == 404


async def test_ticket_assignment_requires_assignee_membership(client: AsyncClient) -> None:
    first = await create_account(client, "assigner@example.com", "Assigning Workspace")
    other = await create_account(client, "outsider@example.com", "Different Workspace")
    headers = {"Authorization": f"Bearer {first['access_token']}"}
    base_url = f"/organizations/{first['organization']['id']}/tickets"

    created = await client.post(
        base_url,
        headers=headers,
        json={"subject": "Needs an owner", "description": "Please assign this"},
    )
    response = await client.patch(
        f"{base_url}/{created.json()['id']}",
        headers=headers,
        json={"assigned_to_id": other["user"]["id"]},
    )

    assert response.status_code == 422

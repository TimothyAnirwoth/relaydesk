from httpx import AsyncClient


async def create_workspace(client: AsyncClient) -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Workspace Owner",
            "email": "owner.customer@example.com",
            "password": "correct-horse-battery",
            "organization_name": "Customer Portal Workspace",
        },
    )
    assert response.status_code == 201
    return response.json()


async def test_customer_can_submit_track_and_reply_to_ticket(client: AsyncClient) -> None:
    account = await create_workspace(client)
    slug = account["organization"]["slug"]
    created = await client.post(
        f"/public/organizations/{slug}/tickets",
        json={
            "requester_name": "Jamie Customer",
            "requester_email": "jamie@example.com",
            "subject": "Cannot access my account",
            "description": "The password reset link is not working.",
        },
    )
    assert created.status_code == 201
    ticket = created.json()
    assert ticket["access_token"]
    headers = {"X-Ticket-Access-Token": ticket["access_token"]}

    tracked = await client.get(f"/public/tickets/{ticket['id']}", headers=headers)
    assert tracked.status_code == 200
    assert tracked.json()["status"] == "open"

    reply = await client.post(
        f"/public/tickets/{ticket['id']}/messages",
        headers=headers,
        json={"body": "I tried again and it still fails."},
    )
    assert reply.status_code == 201
    assert reply.json()["author_name"] == "Jamie Customer"

    messages = await client.get(
        f"/public/tickets/{ticket['id']}/messages",
        headers=headers,
    )
    assert messages.status_code == 200
    assert len(messages.json()) == 1
    assert messages.json()[0]["body"] == "I tried again and it still fails."


async def test_customer_token_is_required_and_invalid_tokens_are_rejected(
    client: AsyncClient,
) -> None:
    account = await create_workspace(client)
    created = await client.post(
        f"/public/organizations/{account['organization']['slug']}/tickets",
        json={
            "requester_name": "Jamie Customer",
            "requester_email": "jamie@example.com",
            "subject": "A billing question",
            "description": "Please explain this charge.",
        },
    )
    ticket_id = created.json()["id"]

    missing = await client.get(f"/public/tickets/{ticket_id}")
    invalid = await client.get(
        f"/public/tickets/{ticket_id}",
        headers={"X-Ticket-Access-Token": "not-the-ticket-token"},
    )
    assert missing.status_code == 401
    assert invalid.status_code == 404


async def test_customer_cannot_see_internal_notes(client: AsyncClient) -> None:
    account = await create_workspace(client)
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    org_id = account["organization"]["id"]
    public = await client.post(
        f"/public/organizations/{account['organization']['slug']}/tickets",
        json={
            "requester_name": "Jamie Customer",
            "requester_email": "jamie@example.com",
            "subject": "Separate public ticket",
            "description": "A public request.",
        },
    )
    public_id = public.json()["id"]
    access = {"X-Ticket-Access-Token": public.json()["access_token"]}
    await client.post(
        f"/organizations/{org_id}/tickets/{public_id}/messages",
        headers=headers,
        json={"body": "Private staff note.", "visibility": "internal"},
    )
    await client.post(
        f"/organizations/{org_id}/tickets/{public_id}/messages",
        headers=headers,
        json={"body": "Visible staff reply.", "visibility": "public"},
    )
    await client.post(
        f"/organizations/{org_id}/tickets/{public_id}/messages",
        headers=headers,
        json={"body": "Never expose this internal note.", "visibility": "internal"},
    )

    messages = await client.get(f"/public/tickets/{public_id}/messages", headers=access)
    assert messages.status_code == 200
    assert [item["body"] for item in messages.json()] == ["Visible staff reply."]


async def test_customer_cannot_reply_after_ticket_is_resolved(client: AsyncClient) -> None:
    account = await create_workspace(client)
    created = await client.post(
        f"/public/organizations/{account['organization']['slug']}/tickets",
        json={
            "requester_name": "Jamie Customer",
            "requester_email": "jamie@example.com",
            "subject": "Resolved request",
            "description": "Please help.",
        },
    )
    ticket_id = created.json()["id"]
    access = {"X-Ticket-Access-Token": created.json()["access_token"]}
    staff = {"Authorization": f"Bearer {account['access_token']}"}
    await client.patch(
        f"/organizations/{account['organization']['id']}/tickets/{ticket_id}",
        headers=staff,
        json={"status": "resolved"},
    )
    reply = await client.post(
        f"/public/tickets/{ticket_id}/messages",
        headers=access,
        json={"body": "One more question."},
    )
    assert reply.status_code == 409

async def test_customer_ticket_submission_is_rate_limited(client: AsyncClient) -> None:
    account = await create_workspace(client)
    endpoint = f"/public/organizations/{account['organization']['slug']}/tickets"
    payload = {
        "requester_name": "Jamie Customer",
        "requester_email": "jamie@example.com",
        "subject": "A support request",
        "description": "Please help with this issue.",
    }

    responses = [
        await client.post(endpoint, json={**payload, "subject": f"Request {index}"})
        for index in range(6)
    ]

    assert [response.status_code for response in responses[:5]] == [201] * 5
    assert responses[5].status_code == 429

async def test_public_ticket_responses_include_security_headers(client: AsyncClient) -> None:
    account = await create_workspace(client)
    response = await client.post(
        f"/public/organizations/{account['organization']['slug']}/tickets",
        json={
            "requester_name": "Jamie Customer",
            "requester_email": "jamie@example.com",
            "subject": "Security header check",
            "description": "Checking response headers.",
        },
    )

    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"

async def test_customer_submission_honeypot_rejects_automated_form_fill(
    client: AsyncClient,
) -> None:
    account = await create_workspace(client)
    response = await client.post(
        f"/public/organizations/{account['organization']['slug']}/tickets",
        json={
            "requester_name": "Automated Bot",
            "requester_email": "bot@example.com",
            "website": "https://spam.example",
            "subject": "Automated request",
            "description": "This submission filled the hidden field.",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Unable to process request"

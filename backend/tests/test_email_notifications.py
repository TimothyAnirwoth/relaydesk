from httpx import AsyncClient

from app.api.routes import public_tickets, tickets
from app.core import config
from app.services.email import send_email


async def create_account(client: AsyncClient) -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "full_name": "Notification Owner",
            "email": "notify-owner@example.com",
            "password": "correct-horse-battery",
            "organization_name": "Notification Workspace",
        },
    )
    assert response.status_code == 201
    return response.json()


async def create_public_ticket(client: AsyncClient, slug: str) -> dict:
    response = await client.post(
        f"/public/organizations/{slug}/tickets",
        json={
            "requester_name": "Customer One",
            "requester_email": "customer@example.com",
            "subject": "Cannot sign in",
            "description": "The sign-in page returns an error.",
        },
    )
    assert response.status_code == 201
    return response.json()


async def test_new_customer_ticket_notifies_workspace_owner(
    client: AsyncClient, monkeypatch
) -> None:
    sent: list[tuple[str, str, str]] = []

    async def capture_email(recipient: str, subject: str, body: str) -> None:
        sent.append((recipient, subject, body))

    monkeypatch.setattr(public_tickets, "send_email", capture_email)
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])

    assert len(sent) == 1
    assert sent[0][0] == account["user"]["email"]
    assert "New support request" in sent[0][1]
    assert ticket["access_token"] not in sent[0][2]


async def test_customer_reply_notifies_workspace_owner(
    client: AsyncClient, monkeypatch
) -> None:
    sent: list[tuple[str, str, str]] = []

    async def capture_email(recipient: str, subject: str, body: str) -> None:
        sent.append((recipient, subject, body))

    monkeypatch.setattr(public_tickets, "send_email", capture_email)
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    response = await client.post(
        f"/public/tickets/{ticket['id']}/messages",
        headers={"X-Ticket-Access-Token": ticket["access_token"]},
        json={"body": "I still cannot sign in."},
    )

    assert response.status_code == 201
    assert len(sent) == 2
    assert sent[-1][0] == account["user"]["email"]
    assert "Customer replied" in sent[-1][1]
    assert "I still cannot sign in." in sent[-1][2]


async def test_only_public_staff_replies_email_the_customer(
    client: AsyncClient, monkeypatch
) -> None:
    sent: list[tuple[str, str, str]] = []

    async def capture_email(recipient: str, subject: str, body: str) -> None:
        sent.append((recipient, subject, body))

    monkeypatch.setattr(tickets, "send_email", capture_email)
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    base = f"/organizations/{account['organization']['id']}/tickets/{ticket['id']}/messages"

    internal = await client.post(
        base, headers=headers, json={"body": "Internal note: investigate logs.", "visibility": "internal"}
    )
    assert internal.status_code == 201
    assert sent == []

    public = await client.post(
        base, headers=headers, json={"body": "We are investigating.", "visibility": "public"}
    )
    assert public.status_code == 201
    assert len(sent) == 1
    assert sent[0][0] == "customer@example.com"
    assert "We are investigating." in sent[0][2]
    assert "Internal note" not in sent[0][2]


async def test_ticket_assignment_notifies_assignee(client: AsyncClient, monkeypatch) -> None:
    sent: list[tuple[str, str, str]] = []

    async def capture_email(recipient: str, subject: str, body: str) -> None:
        sent.append((recipient, subject, body))

    monkeypatch.setattr(tickets, "send_email", capture_email)
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    response = await client.patch(
        f"/organizations/{account['organization']['id']}/tickets/{ticket['id']}",
        headers={"Authorization": f"Bearer {account['access_token']}"},
        json={"assigned_to_id": account["user"]["id"]},
    )

    assert response.status_code == 200
    assert len(sent) == 1
    assert sent[0][0] == account["user"]["email"]
    assert "assigned to you" in sent[0][1]


async def test_email_sender_skips_cleanly_without_smtp_configuration(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "smtp_host", "")
    await send_email("nobody@example.com", "Test notification", "This is a test.")

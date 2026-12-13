from sqlalchemy import select

from app.main import app
from app.models.email_outbox import EmailOutbox
from app.services.email_outbox import decrypt_email_body, deliver_one_email


async def create_account(client):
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


async def create_public_ticket(client, slug):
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


async def outbox_rows():
    async with app.state.test_session_factory() as session:
        result = await session.scalars(select(EmailOutbox).order_by(EmailOutbox.created_at))
        return list(result.all())


async def test_new_customer_ticket_is_transactionally_queued(client) -> None:
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])

    rows = await outbox_rows()
    assert len(rows) == 1
    assert rows[0].recipient == account["user"]["email"]
    assert "New support request" in rows[0].subject
    assert ticket["access_token"] not in decrypt_email_body(rows[0].body)
    assert rows[0].status == "pending"


async def test_customer_reply_is_queued_for_staff(client) -> None:
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    response = await client.post(
        f"/public/tickets/{ticket['id']}/messages",
        headers={"X-Ticket-Access-Token": ticket["access_token"]},
        json={"body": "I still cannot sign in."},
    )

    assert response.status_code == 201
    rows = await outbox_rows()
    assert len(rows) == 2
    assert rows[-1].recipient == account["user"]["email"]
    assert "Customer replied" in rows[-1].subject
    assert "I still cannot sign in." in decrypt_email_body(rows[-1].body)


async def test_only_public_staff_replies_are_queued_for_customer(client) -> None:
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    endpoint = (
        f"/organizations/{account['organization']['id']}/tickets/"
        f"{ticket['id']}/messages"
    )

    internal = await client.post(
        endpoint,
        headers=headers,
        json={"body": "Internal note: investigate logs.", "visibility": "internal"},
    )
    assert internal.status_code == 201
    assert len(await outbox_rows()) == 1

    public = await client.post(
        endpoint,
        headers=headers,
        json={"body": "We are investigating.", "visibility": "public"},
    )
    assert public.status_code == 201
    rows = await outbox_rows()
    assert len(rows) == 2
    assert rows[-1].recipient == "customer@example.com"
    assert "We are investigating." in decrypt_email_body(rows[-1].body)
    assert "Internal note" not in decrypt_email_body(rows[-1].body)


async def test_ticket_assignment_is_queued_for_assignee(client) -> None:
    account = await create_account(client)
    ticket = await create_public_ticket(client, account["organization"]["slug"])
    response = await client.patch(
        f"/organizations/{account['organization']['id']}/tickets/{ticket['id']}",
        headers={"Authorization": f"Bearer {account['access_token']}"},
        json={"assigned_to_id": account["user"]["id"]},
    )

    assert response.status_code == 200
    rows = await outbox_rows()
    assert len(rows) == 2
    assert rows[-1].recipient == account["user"]["email"]
    assert "assigned to you" in rows[-1].subject


async def test_outbox_worker_marks_successful_delivery(client, monkeypatch) -> None:
    account = await create_account(client)
    await create_public_ticket(client, account["organization"]["slug"])
    delivered = []

    async def fake_send(recipient, subject, body):
        delivered.append((recipient, subject, body))

    monkeypatch.setattr("app.services.email.send_email", fake_send)
    assert await deliver_one_email(app.state.test_session_factory) is True

    rows = await outbox_rows()
    assert len(delivered) == 1
    assert rows[0].status == "sent"
    assert rows[0].attempts == 1
    assert rows[0].sent_at is not None


async def test_outbox_worker_schedules_retry_after_delivery_failure(client, monkeypatch) -> None:
    account = await create_account(client)
    await create_public_ticket(client, account["organization"]["slug"])

    async def fail_send(recipient, subject, body):
        raise RuntimeError("SMTP unavailable")

    monkeypatch.setattr("app.services.email.send_email", fail_send)
    assert await deliver_one_email(app.state.test_session_factory) is True

    rows = await outbox_rows()
    assert rows[0].status == "failed"
    assert rows[0].attempts == 1
    assert rows[0].last_error == "SMTP unavailable"

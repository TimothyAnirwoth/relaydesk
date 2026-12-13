# RelayDesk API

FastAPI service for RelayDesk. The API owns authentication, authorization, tenant scoping and business rules. PostgreSQL is managed directly through SQLAlchemy; no hosted backend service is required.

## Requirements

- Python 3.11+
- Docker Compose
- PostgreSQL (provided locally by Docker Compose)

## Setup

From the repository root, copy the example environment file into the backend directory and start PostgreSQL:

    cp .env.example backend/.env
    docker compose up -d db

From this directory, create and activate a virtual environment, then install the project and development dependencies:

    python -m venv .venv
    # Windows PowerShell: .venv\\Scripts\\Activate.ps1
    # macOS/Linux: source .venv/bin/activate
    python -m pip install -e ".[dev]"

Apply database migrations and run the API:

    alembic upgrade head
    uvicorn app.main:app --reload

API docs: http://localhost:8000/docs

Run checks:

    ruff check app tests
    pytest -q

GitHub Actions runs these lint and test checks automatically for backend changes on pushes to `main` and on pull requests. The API test suite uses an isolated in-memory SQLite database; it does not require a running PostgreSQL service.

## Authentication endpoints

- `POST /auth/register`: creates a user, a first organisation and an Owner membership in one database transaction. When email verification is enabled, it sends a one-time verification link and does not issue a session yet.
- `POST /auth/login`: verifies the password and returns a signed JWT access token; production accounts must be verified first.
- `POST /auth/verify-email`: consumes a one-time email verification token.
- `POST /auth/resend-verification`: requests another verification email without disclosing whether an account exists.
- `POST /auth/forgot-password`: requests a one-time password reset link using a generic response.
- `POST /auth/reset-password`: consumes a reset token and changes the password.
- `GET /auth/me`: returns the user represented by a valid Bearer token.
- `GET /auth/organizations`: lists organisations the authenticated user belongs to.

Passwords are hashed with Argon2. Account verification and password-reset tokens are random, expire after 24 hours and one hour respectively, are single-use, and are stored only as SHA-256 hashes. The JWT signing key is read from `AUTH_SECRET_KEY`; replace the development value with a strong random secret before deployment. Production configuration must set `REQUIRE_EMAIL_VERIFICATION=true` and `FRONTEND_BASE_URL` to the public HTTPS frontend origin. Access tokens expire after 30 minutes by default.

## Team endpoint

- `GET /organizations/{organization_id}/members`: returns the authenticated member's organisation directory, including each member's name, email and organisation role. Membership is verified before the directory is returned.

## Ticket endpoints

Ticket endpoints are nested under `/organizations/{organization_id}/tickets`. Every request requires a valid user token and an active membership in the path organisation. The organisation ID is a selector, not proof of access: the API checks membership before returning or changing data.

- Create, list, filter and retrieve tickets.
- Update status and priority.
- Assign tickets to an organisation member (Owner/Admin only).
- Add public replies and internal notes.
- Read ticket event history.

Statuses: `open`, `in_progress`, `waiting`, `resolved`, `closed`.
Priorities: `low`, `normal`, `high`, `urgent`.

Internal notes are visible to authenticated organisation members. Customer-facing message queries explicitly filter to messages with `visibility=public`.

## Customer portal

- `POST /public/organizations/{organization_slug}/tickets`: accept a customer request without a staff account. Returns the ticket ID and a one-time random access token.
- `GET /public/tickets/{ticket_id}`: retrieve ticket status using the `X-Ticket-Access-Token` header.
- `GET /public/tickets/{ticket_id}/messages`: retrieve public conversation messages only.
- `POST /public/tickets/{ticket_id}/messages`: add a customer reply while the ticket is open or waiting.

Only a SHA-256 hash of the customer access token is stored. The raw token is returned once at ticket creation and must be kept by the customer. Customer endpoints never return internal notes. The portal displays the token so it can be saved securely; email notifications do not contain the access token.

Public ticket submissions are limited to 5 requests per minute per client IP, and customer replies are limited to 10 per minute. The customer form also includes a hidden honeypot field to reject basic automated form submissions. The API also adds anti-sniffing, frame-denial and referrer-policy headers; authentication and public-ticket responses are marked `Cache-Control: no-store`. The current rate limiter uses in-process memory and is intended for a single API process. Before running multiple workers or replicas, configure shared Redis-backed rate limiting or equivalent limits at a trusted ingress. Ensure the ASGI server is configured to trust forwarded client IP headers only from your actual reverse proxy; do not trust arbitrary client-supplied forwarding headers.

## Email notifications

RelayDesk sends plain-text notifications for new customer requests, customer replies, public staff replies and ticket assignments. Internal notes never trigger customer email. SMTP is an adapter configured through environment variables, so the application workflow does not depend on a specific email vendor.

Configure SMTP_HOST, SMTP_PORT, SMTP_FROM_EMAIL, and (when required) SMTP_USERNAME / SMTP_PASSWORD. By default, port 587 with STARTTLS is used. For implicit TLS, set SMTP_USE_SSL=true and SMTP_STARTTLS=false. Leave SMTP_HOST blank to disable the worker during local development; notifications are still written to the outbox and remain pending until SMTP is configured. The API workflow is not blocked by delivery.

Email messages are inserted into the PostgreSQL `email_outbox` table in the same transaction as the ticket or account event. Message bodies are encrypted at rest with Fernet; production must configure a dedicated `OUTBOX_ENCRYPTION_KEY` and retain it while queued messages exist. A lifespan-managed worker claims rows with `SELECT FOR UPDATE SKIP LOCKED`, sends them through the SMTP adapter, and records sent/failed/dead state. Failed messages retry with exponential backoff up to eight attempts. The worker starts only when `SMTP_HOST` is configured; without SMTP, messages remain pending. This is a durable database-backed queue, but delivery is at-least-once: an ambiguous provider response or process crash can cause a duplicate email. Monitor failed/dead rows and SMTP errors. Configure valid sender credentials and domain authentication (SPF/DKIM/DMARC).

## Data model

- `users`: global user identities and password hashes
- `organizations`: customer workspaces
- `organization_memberships`: the user's role in an organisation (owner, admin or agent)
- `tickets`: organisation-scoped support requests
- `ticket_messages`: public replies and internal notes
- `ticket_events`: append-only ticket activity records
- `email_outbox`: durable outbound email queue and delivery state
- `auth_tokens`: hashed, expiring email-verification and password-reset tokens

Every organisation-owned record carries an `organization_id`. Queries scope records by that ID, and membership is verified server-side before access is granted.

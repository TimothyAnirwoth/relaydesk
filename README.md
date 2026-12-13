# RelayDesk

A multi-tenant customer support platform for teams to receive, organise, assign and resolve customer requests.

> **Status:** Early development. The API now includes user authentication, organisation onboarding and the first tenant-scoped ticket and conversation workflows. The web client includes an authenticated staff workspace and a customer-facing support portal with token-based ticket tracking and public replies.

## Product scope

- Organisation workspaces with Owner, Admin and Agent roles.
- Ticket inbox with status, priority, assignment and filtering.
- Customer ticket submission, token-based tracking and public replies.
- Staff conversations, private internal notes and activity history.
- Ticket activity history and operational dashboard.
- Tenant isolation: organisation members can only access data belonging to their organisation.

## Development quality checks

GitHub Actions runs backend Ruff and Pytest checks, PostgreSQL migration upgrade/downgrade verification, and frontend TypeScript, ESLint and production-build checks. Backend API tests use an isolated in-memory SQLite database; a separate CI job validates migrations against PostgreSQL 16.

## Architecture

- **Web:** Next.js, React, TypeScript and Tailwind CSS.
- **API:** Python, FastAPI and Pydantic.
- **Persistence:** PostgreSQL, SQLAlchemy 2.x and Alembic.
- **Authentication:** Argon2 password hashing and signed JWT access tokens.
- **Testing:** Pytest and HTTPX; isolated SQLite database for API tests.
- **Local services:** Docker Compose.

The API owns business rules and authorization. The browser is never trusted to supply permissions or tenant membership. RelayDesk does not use Supabase.

## Repository layout

```text
relaydesk/
├── backend/       # FastAPI service, models, migrations and tests
├── frontend/      # Next.js staff workspace and customer portal
├── docs/          # Architecture and development notes
└── docker-compose.yml
```

## API endpoints

| Method | Endpoint | Purpose | Authentication |
|---|---|---|---|
| GET | `/health` | Process liveness | No |
| GET | `/ready` | Database readiness | No |
| POST | `/auth/register` | Create user, organisation and Owner membership | No |
| POST | `/auth/login` | Exchange credentials for access token | No |
| GET | `/auth/me` | Return authenticated user | Bearer token |
| GET | `/auth/organizations` | List the user's organisation memberships | Bearer token |
| POST | `/organizations/{organization_id}/tickets` | Create ticket | Member |
| GET | `/organizations/{organization_id}/tickets` | List and filter tickets | Member |
| GET | `/organizations/{organization_id}/members` | List organisation team members | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}` | Retrieve ticket | Member |
| PATCH | `/organizations/{organization_id}/tickets/{ticket_id}` | Update status, priority or assignment | Member; Owner/Admin for assignment |
| POST | `/organizations/{organization_id}/tickets/{ticket_id}/messages` | Add reply or internal note | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}/messages` | Read conversation | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}/events` | Read activity history | Member |
| POST | `/public/organizations/{organization_slug}/tickets` | Submit a customer request | No; returns a one-time access token |
| GET | `/public/tickets/{ticket_id}` | Track a customer ticket | Ticket access token |
| GET | `/public/tickets/{ticket_id}/messages` | Read public replies | Ticket access token |
| POST | `/public/tickets/{ticket_id}/messages` | Send a customer reply | Ticket access token |

Ticket statuses: `open`, `in_progress`, `waiting`, `resolved`, `closed`. Priorities: `low`, `normal`, `high`, `urgent`.

Interactive API documentation is available at `/docs` in development.

## Run locally

From the repository root, copy `.env.example` to `backend/.env`, then start PostgreSQL:

```bash
cp .env.example backend/.env
docker compose up -d db
```

Set up and run the API:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

Run checks from `backend`:

```bash
ruff check .
pytest
```

## Email notifications\n\nThe API can send plain-text ticket notifications through any compatible SMTP service. Set `SMTP_HOST`, `SMTP_PORT` and `SMTP_FROM_EMAIL` in `backend/.env`; add `SMTP_USERNAME` and `SMTP_PASSWORD` when authentication is required. SMTP is optional in local development. Internal notes and customer access tokens are never included in notification emails. Delivery currently uses FastAPI background tasks, not a durable queue; see the [backend documentation](backend/README.md#email-notifications) for production limitations.\n\n## Security principles

1. Every organisation-owned record is scoped to an organisation.
2. The API derives the authenticated user from a verified credential.
3. Every ticket operation verifies organisation membership server-side.
4. Only Owners and Admins can assign tickets, and assignees must belong to that organisation.
5. Internal notes are staff-only; customer-facing message queries return only public messages.
6. Customer ticket access tokens are random, returned once and stored only as SHA-256 hashes.
6. Public ticket creation and customer replies have per-IP rate limits; customer submission forms include a honeypot; auth and public ticket responses use no-store caching and security headers.
7. Secrets are loaded from environment variables and never committed.
9. Tenant isolation, customer-token access, rate limits and notification visibility rules are covered by automated tests.

**Deployment warning:** replace the development JWT secret with a long, random secret before deploying. Never use the example secret in production. The current rate limiter uses in-process memory; multi-worker or multi-replica deployments must use shared Redis storage or equivalent rate limiting at a trusted ingress.

## License

No license has been selected yet. All rights reserved by the repository owner unless a license is added.


Start the web client in a second terminal after the API is running:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The frontend runs at http://localhost:3000. Its server-side `API_BASE_URL` defaults to http://localhost:8000. Access tokens are held in an HttpOnly cookie and API requests are proxied through Next.js.

# RelayDesk

A multi-tenant customer support platform for teams to receive, organise, assign and resolve customer requests.

> **Status:** Early development. The API now includes user authentication, organisation onboarding and the first tenant-scoped ticket and conversation workflows. The web client is upcoming.

## Product scope

- Organisation workspaces with Owner, Admin and Agent roles.
- Ticket inbox with status, priority, assignment and filtering.
- Customer conversations and private internal notes.
- Ticket activity history and operational dashboard.
- Tenant isolation: organisation members can only access data belonging to their organisation.

## Architecture

- **Web:** Next.js, React, TypeScript and Tailwind CSS (planned).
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
├── frontend/      # Next.js application (upcoming)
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
| POST | `/organizations/{organization_id}/tickets` | Create ticket | Member |
| GET | `/organizations/{organization_id}/tickets` | List and filter tickets | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}` | Retrieve ticket | Member |
| PATCH | `/organizations/{organization_id}/tickets/{ticket_id}` | Update status, priority or assignment | Member; Owner/Admin for assignment |
| POST | `/organizations/{organization_id}/tickets/{ticket_id}/messages` | Add reply or internal note | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}/messages` | Read conversation | Member |
| GET | `/organizations/{organization_id}/tickets/{ticket_id}/events` | Read activity history | Member |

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

## Security principles

1. Every organisation-owned record is scoped to an organisation.
2. The API derives the authenticated user from a verified credential.
3. Every ticket operation verifies organisation membership server-side.
4. Only Owners and Admins can assign tickets, and assignees must belong to that organisation.
5. Internal notes are staff-only; customer-facing endpoints must explicitly exclude them.
6. Secrets are loaded from environment variables and never committed.
7. Tenant isolation and authorization are covered by automated tests.

**Deployment warning:** replace the development JWT secret with a long, random secret before deploying. Never use the example secret in production.

## License

No license has been selected yet. All rights reserved by the repository owner unless a license is added.

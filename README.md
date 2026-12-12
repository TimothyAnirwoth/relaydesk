# RelayDesk

A multi-tenant customer support platform for teams to receive, organise, assign and resolve customer requests.

> **Status:** Early development. The API foundation and local PostgreSQL setup are committed; database persistence, authentication, ticket workflows and the web client are upcoming.

## Product scope

- Organisation workspaces with Owner, Admin and Agent roles.
- Ticket inbox with status, priority, assignment and filtering.
- Customer conversations and private internal notes.
- Ticket activity history and operational dashboard.
- Tenant isolation: organisation members can only access data belonging to their organisation.

## Architecture

- **Web:** Next.js, React, TypeScript and Tailwind CSS (planned).
- **API:** Python, FastAPI and Pydantic.
- **Persistence:** PostgreSQL, SQLAlchemy 2.x and Alembic (next milestone).
- **Testing:** Pytest for the API; Vitest and Playwright for the web client (planned).
- **Local services:** Docker Compose.

The API owns business rules and authorization. The browser is never trusted to supply permissions or tenant membership. RelayDesk does not use Supabase.

## Repository layout

```text
relaydesk/
├── backend/       # FastAPI service
├── frontend/      # Next.js application (upcoming)
├── docs/          # Architecture and development notes
└── docker-compose.yml
```

## Current API foundation

The FastAPI application currently exposes:
- `GET /` — service identity.
- `GET /health` — process liveness.
- `GET /ready` — temporary readiness response (database check will be added with persistence).

Interactive API documentation is available at `/docs` in development.

## Run locally

Start PostgreSQL from the repository root:

```bash
docker compose up -d db
```

Set up the API:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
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
3. Every operation checks membership and role on the server.
4. Internal notes are never returned to customers or unauthorized agents.
5. Secrets are loaded from environment variables and never committed.
6. Tenant isolation and authorization are covered by automated tests.

## License

No license has been selected yet. All rights reserved by the repository owner unless a license is added.

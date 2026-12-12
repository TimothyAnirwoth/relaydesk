# RelayDesk API

FastAPI service for RelayDesk. The API owns authentication, authorization, tenant scoping and business rules. PostgreSQL is managed directly through SQLAlchemy; no hosted backend service is required.

## Requirements

- Python 3.11+
- Docker Compose
- PostgreSQL (provided locally by Docker Compose)

## Setup

From this directory, create and activate a virtual environment, then install the project and development dependencies:

    python -m venv .venv
    # Windows PowerShell: .venv\\Scripts\\Activate.ps1
    # macOS/Linux: source .venv/bin/activate
    python -m pip install -e ".[dev]"

Copy the repository root .env.example to .env, then start PostgreSQL from the repository root:

    docker compose up -d db

Apply database migrations from the backend directory:

    alembic upgrade head

Run the API:

    uvicorn app.main:app --reload

API docs: http://localhost:8000/docs

Run checks:

    ruff check .
    pytest

## Initial data model

- users: global user identities and password hashes
- organizations: customer workspaces
- organization_memberships: the user's role in an organisation (owner, admin or agent)

Every organisation-owned record added later must carry an organization_id. The API must derive the active organisation from an authenticated membership and enforce that scope server-side.

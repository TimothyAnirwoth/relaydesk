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

    ruff check .
    pytest

## Authentication endpoints

- `POST /auth/register`: creates a user, a first organisation and an Owner membership in one database transaction.
- `POST /auth/login`: verifies the password and returns a signed JWT access token.
- `GET /auth/me`: returns the user represented by a valid Bearer token.

Passwords are hashed with Argon2. The JWT signing key is read from `AUTH_SECRET_KEY`; replace the development value with a strong random secret before deployment. Access tokens currently expire after 30 minutes by default.

## Data model

- `users`: global user identities and password hashes
- `organizations`: customer workspaces
- `organization_memberships`: the user's role in an organisation (owner, admin or agent)

Every organisation-owned record added later must carry an `organization_id`. The API must derive the active organisation from an authenticated membership and enforce that scope server-side.

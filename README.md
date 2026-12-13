# RelayDesk

A multi-tenant customer support platform for teams to receive, organise, assign and resolve customer requests.

> **Status:** Portfolio project in active development. RelayDesk includes an authenticated staff workspace, a customer-facing ticket portal, tenant-scoped ticket workflows, SMTP notifications, account verification and password recovery.

## Product capabilities

- Organisation workspaces with Owner, Admin and Agent roles.
- Shared ticket inbox with status, priority, search and assignment.
- Customer ticket submission, token-based tracking and public replies.
- Staff conversations, private internal notes and activity history.
- Email notifications for ticket creation, customer replies, public staff replies and assignments.
- Durable email outbox with retry scheduling and delivery state.
- Optional email verification and one-time password reset links.
- Tenant isolation: organisation members can only access data belonging to their organisation.

## Technology

- **Web:** Next.js, React, TypeScript and Tailwind CSS.
- **API:** Python, FastAPI and Pydantic.
- **Database:** PostgreSQL, SQLAlchemy 2.x and Alembic.
- **Authentication:** Argon2 password hashing, signed JWT access tokens and hashed one-time account tokens.
- **Email:** Provider-independent SMTP adapter and database-backed outbox.
- **Testing:** Pytest, HTTPX, Ruff and GitHub Actions.
- **Deployment:** Dockerfiles and Docker Compose production configuration.

RelayDesk does not use Supabase. The API owns business rules and authorization; browser-supplied tenant identifiers are never treated as proof of membership.

## Repository layout

```text
relaydesk/
├── backend/                    # FastAPI, models, migrations and tests
├── frontend/                   # Next.js staff workspace and customer portal
├── docs/                       # Architecture and development notes
├── docker-compose.yml          # Local PostgreSQL
└── docker-compose.production.yml
```

## Local development

From the repository root:

```bash
cp .env.example backend/.env
docker compose up -d db
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

In another terminal:

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The API runs at http://localhost:8000 and the web client at http://localhost:3000. Set SMTP variables in backend/.env to enable email delivery. With SMTP disabled, queued messages remain pending until a configured worker is started.

## Production deployment

A Docker Compose production stack is provided in docker-compose.production.yml. Copy .env.production.example to .env.production, fill in the required secrets, then run:

```bash
docker compose --env-file .env.production -f docker-compose.production.yml up --build -d
```

Terminate TLS at a trusted reverse proxy and expose only the web service publicly. Keep PostgreSQL private, use strong secrets, configure SMTP and backups, and review docs/deployment.md before deployment. The included rate limiter is in-process; a multi-replica deployment needs shared rate limiting at the ingress or a shared store.

## Quality checks

GitHub Actions runs backend Ruff/Pytest, PostgreSQL migration upgrade/downgrade verification, and frontend TypeScript, ESLint and production-build checks.

## Security notes

- Organisation membership is verified server-side on every staff ticket request.
- Internal notes are never returned through customer-facing endpoints or included in customer email.
- Customer ticket tokens and account action tokens are stored as SHA-256 hashes.
- Email verification and password reset tokens expire and are single-use.
- Password reset requests use a generic response to avoid account enumeration.
- Email notifications are inserted into the outbox in the same database transaction as the triggering ticket change.

See the backend README and docs/deployment.md for implementation details and operational limitations.

## License

No license has been selected yet. All rights reserved by the repository owner unless a license is added.

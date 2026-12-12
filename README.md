# RelayDesk

A multi-tenant customer support platform for teams to receive, organise, assign and resolve customer requests.

> **Status:** Early development. The repository is being built incrementally; features are not considered complete until implemented and tested.

## Product scope

- Organisation workspaces with Owner, Admin and Agent roles.
- Ticket inbox with status, priority, assignment and filtering.
- Customer conversations and private internal notes.
- Ticket activity history and operational dashboard.
- Tenant isolation: organisation members can only access data belonging to their organisation.

## Architecture

RelayDesk is a modular application with a separately deployable web client and API:

- **Web:** Next.js, React, TypeScript and Tailwind CSS.
- **API:** Python, FastAPI and Pydantic.
- **Persistence:** PostgreSQL, SQLAlchemy 2.x and Alembic.
- **Testing:** Pytest for the API; Vitest and Playwright for the web client.
- **Deployment:** Docker for local services; production hosting will be selected after the application foundation is stable.

The API owns business rules and authorization. The browser must never be trusted to supply its own permissions or tenant membership. Database access is performed through the API; no Supabase dependency is planned.

## Repository layout

```text
relaydesk/
├── backend/       # FastAPI service
├── frontend/      # Next.js application (added in a later milestone)
├── docs/          # Architecture and development notes
├── docker-compose.yml
└── README.md
```

## Development status

| Area | Status |
| --- | --- |
| Product scope and architecture | Defined |
| API foundation and health checks | In progress |
| Database schema and migrations | Planned |
| Authentication and organisation membership | Planned |
| Ticket lifecycle and conversations | Planned |
| Web application | Planned |
| Automated tests and deployment | Planned |

## Security principles

1. Every organisation-owned record is scoped to an organisation.
2. The API derives the authenticated user from a verified credential.
3. Every operation checks the user's membership and role on the server.
4. Internal notes are never returned to customers or unauthorized agents.
5. Secrets are loaded from environment variables and never committed.
6. Tenant isolation and authorization are covered by automated tests.

## License

No license has been selected yet. All rights reserved by the repository owner unless a license is added.

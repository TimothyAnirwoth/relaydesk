# RelayDesk architecture

## System boundaries

- Next.js is the presentation layer.
- FastAPI owns validation, authentication, authorization and business workflows.
- PostgreSQL is the source of truth.
- SQLAlchemy maps domain entities; Alembic versions schema changes.

## Multi-tenancy

Organisation-owned records carry an `organization_id`. Requests must resolve the authenticated principal, then verify active membership in the target organisation before accessing its resources. Tenant scope must be derived from verified membership, not trusted from client input.

## Core domain

- User profile
- Organization
- Organization membership (Owner, Admin, Agent)
- Ticket (Open, In progress, Waiting, Resolved, Closed)
- Ticket message (public reply or internal note)
- Ticket event (append-only activity history)
- Invitation

## Security requirements

- Passwords must be stored using a modern password hashing algorithm, never plaintext.
- Credentials and signing keys must remain outside source control.
- Authorization is checked on every request and object access.
- Internal notes are excluded from customer-facing response schemas.
- Cross-tenant access denial must be covered by automated tests.

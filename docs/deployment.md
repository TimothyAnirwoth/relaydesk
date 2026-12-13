# Deployment guide

## Included stack

The production Compose file builds three services:

- PostgreSQL 16 with a persistent named volume and health check.
- FastAPI backend, which applies Alembic migrations before starting.
- Next.js standalone frontend, exposed on the configured WEB_PORT.

The API and database are not published on host ports. Only the web service is exposed. Terminate HTTPS at a trusted reverse proxy or managed load balancer in front of the web service.

## Prepare secrets

Copy the template:

    cp .env.production.example .env.production

Set unique values for POSTGRES_PASSWORD, AUTH_SECRET_KEY and OUTBOX_ENCRYPTION_KEY. Generate a cryptographically random signing key, for example with:

    python -c "import secrets; print(secrets.token_urlsafe(48))"

Generate OUTBOX_ENCRYPTION_KEY with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'. Do not rotate it while encrypted messages remain pending, because the worker needs the same key to decrypt them. Use a URL-safe database password because the Compose template builds DATABASE_URL from the credentials. Do not commit .env.production or place secrets in source control.

Set CORS_ORIGINS to a JSON array containing the exact HTTPS web origin, for example ["https://support.example.com"]. Set FRONTEND_BASE_URL to that same public web origin. Configure SMTP credentials and a verified sender domain. Production configuration forces email verification on and rejects the development JWT secret.

## Build and start

    docker compose --env-file .env.production -f docker-compose.production.yml up --build -d

Inspect service status and logs:

    docker compose --env-file .env.production -f docker-compose.production.yml ps
    docker compose --env-file .env.production -f docker-compose.production.yml logs -f api web

The API health check uses /ready, which verifies database connectivity. The API container applies migrations at startup; take a database backup before deploying schema changes.

## Reverse proxy and network

- Configure TLS and redirect HTTP to HTTPS at the reverse proxy.
- Proxy the public hostname to the web service on port 3000.
- Do not expose the API or PostgreSQL directly to the public internet.
- Configure trusted proxy/client-IP handling before relying on per-IP limits.
- Set appropriate request body limits, connection timeouts and security headers at the edge.

The current SlowAPI limiter stores counters in process memory. The API container runs one Uvicorn worker. If you run multiple API replicas, enforce equivalent limits at the trusted ingress or move rate limiting to shared storage. The email outbox uses PostgreSQL row locks and can be processed by multiple replicas without intentionally claiming the same pending row concurrently.

## Email delivery operations

Ticket and account emails are persisted in email_outbox in the same transaction as the event that caused them. The worker claims pending messages with SELECT FOR UPDATE SKIP LOCKED, records attempts, and retries failures with exponential backoff. Messages are marked dead after eight failed attempts. Inspect the table for pending, failed and dead messages during operations. SMTP delivery is at-least-once: a process can fail after the provider accepted an email but before the database records it as sent, which can result in a duplicate on retry.

Use a real SMTP provider, configure SPF/DKIM/DMARC for the sender domain, and monitor dead messages and SMTP errors. Do not include customer access tokens or internal notes in notifications.

## Backups and recovery

Back up PostgreSQL regularly and test restoration. The named Docker volume is persistent storage, not a backup. Store backups outside the deployment host with access controls and retention. Keep a copy of the production environment secrets in an approved secrets manager.

## Current production limitations

- Rate limiting is in-process; multi-replica deployments require shared/edge limits.
- Email outbox has retry state but no admin UI, dead-letter replay command or delivery dashboard yet.
- Customer ticket access tokens are displayed once at submission; no recovery flow exists.
- SMTP delivery is at-least-once and may produce a duplicate after an ambiguous network failure.
- Email verification and password reset tokens are single-use and expire; verification is required in production.
- Configure a reverse proxy for TLS; the Compose stack does not itself provide HTTPS or a domain.

# RelayDesk Web

Next.js staff workspace for RelayDesk.

## Run locally

Requirements: Node.js 20.9+, npm, PostgreSQL and the FastAPI backend.

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The API defaults to http://localhost:8000; set `API_BASE_URL` to the backend's server-side URL. Do not expose it through a `NEXT_PUBLIC_` variable.

## M5 functionality

- Sign in and register an organisation
- HttpOnly cookie for the access token; browser JavaScript never reads the JWT
- Same-origin Next.js API proxy
- Organisation membership lookup
- Ticket inbox, search, create, status updates and public replies

Customer-facing ticket submission, invitations, assignment controls and internal-note composition remain future milestones.
# RelayDesk Web

Next.js staff workspace and customer portal for RelayDesk.

## Run locally

Requirements: Node.js 20.9+, npm, PostgreSQL and the FastAPI backend.

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The API defaults to http://localhost:8000; set `API_BASE_URL` to the backend's server-side URL. Do not expose it through a `NEXT_PUBLIC_` variable.

## Staff workspace

- Sign in and register an organisation
- HttpOnly cookie for the access token; browser JavaScript never reads the JWT
- Same-origin Next.js API proxy
- Organisation membership lookup
- Ticket inbox, search, create, status updates, assignment and public replies
- Organisation team directory for assignee selection
- Private internal notes and recent ticket activity timeline

## Customer portal

Open the workspace and use **Customer portal** to open the public request page for your organisation. Share `/support/{organisation-slug}` with customers. Customers can submit a request, save the one-time ticket access token, return with their ticket ID and token, view public replies, and send follow-up messages. The Next.js proxy forwards customer token authentication without requiring a staff login.

The access token is only shown after submission. There is no email delivery or token recovery yet, so customers must save the token. Internal notes are never exposed through the public portal.

Invitations and role-management controls remain future milestones. Assignment is enforced by the API: only Owners and Admins can assign tickets.

## Continuous integration

GitHub Actions runs the frontend quality checks when frontend files change. The pipeline installs dependencies, runs the TypeScript compiler, checks ESLint, and creates a production build. The combined backend workflow also runs these checks on pushes and pull requests affecting either application. See `.github/workflows/frontend-ci.yml` and `.github/workflows/backend-ci.yml` in the repository root.

Run the same checks locally before opening a pull request:

```bash
npm run typecheck
npm run lint
npm run build
```

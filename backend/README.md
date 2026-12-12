# RelayDesk API

FastAPI service for RelayDesk. The API will own authentication, authorization, tenant scoping and business rules.

## Requirements
- Python 3.11+
- Docker Compose (for local PostgreSQL)

## Setup
From this directory:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Copy the root `.env.example` to `.env`, then start PostgreSQL from the repository root:

```bash
docker compose up -d db
```

Run the API from `backend`:

```bash
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

Run checks:

```bash
ruff check .
pytest
```

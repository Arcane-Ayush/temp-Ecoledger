# EcoLedger

Multi-tenant carbon accounting and CBAM data-preparation backend built as a FastAPI + PostgreSQL modular monolith.

> **Status (Stage 1):** Core backend skeleton, unified error handling, health/readiness probes, SQLAlchemy 2.x models, and Alembic initial migration (`0001_core_tenancy_docs_jobs`) backed by local PostgreSQL. Authentication endpoints, uploads, guardrails, and CBAM calculations are added in Stages 2–6+.

## Architecture & Directory Layout

```text
backend/
  pyproject.toml
  alembic.ini
  alembic/versions/       # Reversible schema migrations
  app/
    main.py               # FastAPI app factory & middleware
    core/                 # Settings, logging, unified error envelope
    db/                   # SQLAlchemy DeclarativeBase, session lifecycle
    modules/
      health/             # GET /healthz, GET /readyz
      organizations/      # Organizations & memberships (Stage 2 routes)
      installations/      # Tenant-scoped plants (Stage 2 routes)
      documents/          # Controlled intake & metadata (Stage 3)
      jobs/               # Processing jobs & append-only events (Stage 3)
      evidence/           # Append-only audit events (Stage 3/4)
  tests/                  # API & real PostgreSQL integration tests
contracts/                # Exported OpenAPI & example payloads (Stage 5)
docs/                     # Project context, ADRs, stage prompts
```

## Quick Start (Linux)

### 1. Start PostgreSQL

**Option A — Docker Compose (recommended for team consistency):**
```bash
docker compose up -d postgres
```

**Option B — Local PostgreSQL binary (e.g. Fedora `/usr/pgsql-18` without Docker):**
If PostgreSQL is installed locally, initialize/start a local cluster on port `5433` with database `ecoledger`, user `ecoledger`, password `dev_only_password` (or adjust `.env` `DATABASE_URL` to match port `5432`).

### 2. Configure Environment & Python Virtualenv

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e "./backend[dev]"
```

### 3. Run Alembic Migrations & Inspect Tables

```bash
cd backend
alembic upgrade head
```

Inspect the created tables with `psql`:
```bash
PGPASSWORD=dev_only_password psql -h 127.0.0.1 -p 5433 -U ecoledger -d ecoledger -c '\dt'
PGPASSWORD=dev_only_password psql -h 127.0.0.1 -p 5433 -U ecoledger -d ecoledger -c '\d documents'
```

### 4. Run Backend Server & Checks

```bash
# From backend/
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# In another terminal (from backend/):
ruff check app tests
mypy app
pytest
```

Visit `http://127.0.0.1:8000/docs` or test:
```bash
curl -sS http://127.0.0.1:8000/healthz
curl -sS http://127.0.0.1:8000/readyz
```

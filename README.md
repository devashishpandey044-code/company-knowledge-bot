<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/cairn-mark-dark.svg">
    <img src="docs/brand/cairn-mark.svg" alt="" width="72">
  </picture>
</p>

<h1 align="center">Cairn</h1>

<p align="center"><b>Answers from your company's documents, with sources you can check.</b></p>

<p align="center">
  <a href="https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/ci.yml"><img src="https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/deploy.yml"><img src="https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/deploy.yml/badge.svg" alt="Deploy"></a>
  <img src="https://img.shields.io/badge/python-3.12-blue" alt="Python 3.12">
  <img src="https://img.shields.io/badge/react-19-blue" alt="React 19">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license">
</p>

Cairn is a **multi-tenant RAG (Retrieval-Augmented Generation) platform**. Companies upload their
documents; employees ask questions in a chat and get **streamed answers with citations** to
the exact file and page, or an honest **"I don't know"** when the documents don't say.

Every company's data is isolated **inside the database itself** (PostgreSQL Row-Level
Security), and answer quality is **measured on every pull request**.

## Results

Measured on a golden dataset of 24 questions about a fictional company
([details](evals/reports/answer_eval_latest.md)):

| What is measured | Result |
|---|---|
| Retrieval: right passage in the top 3 (hit@3), checked in CI on every PR | **0.95** |
| Retrieval: Mean Reciprocal Rank (MRR) | **0.91** |
| Answers with the correct facts | **20/20** |
| Answers citing the correct document | **20/20** |
| Honest "I don't know" for questions the documents can't answer | **4/4** |
| Overall pass rate: prompt v2 → prompt v3 (improvement found by the evaluation) | **88% → 100%** |
| Automated tests: backend (unit, integration with real Postgres and Redis, evaluation) + web app | **164 + 34** |

## Features

**Answers you can trust**
- Self-correcting retrieval loop built with **LangGraph**: rewrites follow-up questions,
  grades the retrieved chunks with the LLM, and retries with a reworded query
- Numbered **citations** (file, page, snippet) on every answer; "I don't know" instead of
  guessing; document text is treated as data, never as instructions (prompt-injection defence)
- **Streaming** answers over Server-Sent Events, with private saved **chat history**

**Multi-company SaaS foundations**
- Organizations, roles (owner / admin / member) and secure one-time **invite links**
- Team management: pending invites, revoke, change roles, remove people (the owner is
  protected, nobody can change their own role, removed people are signed out everywhere)
- JWT access tokens + rotating refresh tokens with **reuse detection**
- **PostgreSQL Row-Level Security**: the app connects as a non-superuser and every query is
  limited to one company by the database (fails closed)
- Per-user **rate limits** and per-company **daily AI quotas**, with a usage endpoint

**Document pipeline**
- Upload PDF, DOCX, TXT and MD with type checks (magic bytes), size limit and duplicate
  detection; files stored in **S3-compatible** storage
- Background processing with **Celery** (retries with backoff): extract, clean, chunk
  (page-aware), embed locally with **fastembed**, index with **pgvector HNSW**

**Web app**
- React + TypeScript single-page app: sign-in, workspace sign-up, document library with
  drag-and-drop upload (with progress), live processing status, search and filters
- Chat with answers that stream in word by word, numbered source chips that open the exact
  passage, a sources list, honest "not found" replies, a stop button and private chat history
- Overview dashboard: today's AI usage against the company limit, documents by status, team
  size and a getting-started checklist for new workspaces
- Team page: invite people with a link that is shown once (the secret sits after `#`, so it
  never reaches server logs), revoke invites, change roles and remove people
- Accessible components (Radix UI), light and dark themes, responsive down to phones
- Access token kept only in memory; refresh token in an **httpOnly, SameSite=Strict cookie**,
  refreshed once and retried automatically when a request gets 401

**Engineering quality**
- **LLM gateway** (LiteLLM): any provider with one config line, retries, timeouts, fallback
- **Evaluation suite**: retrieval quality gate in CI + answer evaluation with the real LLM
- CI: ruff, mypy, unit, integration (testcontainers) and evaluation tests, plus
  **gitleaks** secret scanning; protected `main` branch, every change through a pull request
- Architecture decisions recorded as **ADRs**

## Architecture

```mermaid
flowchart LR
    U["Employee / Admin"] -->|"HTTPS + JWT"| API["FastAPI API"]
    API -->|"SQL with Row-Level Security"| PG[("PostgreSQL + pgvector")]
    API -->|"rate limits, quotas, job queue"| R[("Redis")]
    API -->|"store files"| S3[("RustFS / S3")]
    W["Celery worker"] -->|"take jobs"| R
    W -->|"read files"| S3
    W -->|"save chunks + embeddings"| PG
    API --> EMB["fastembed<br/>bge-small, runs locally"]
    W --> EMB
    API -->|"rewrite, grade, answer"| GW["LiteLLM gateway"]
    GW --> LLM["Groq: gpt-oss-20b<br/>+ optional fallback provider"]
```

How a question is answered:

```mermaid
flowchart TD
    Q["Question + recent chat history"] --> RW["rewrite<br/>follow-up into a standalone query"]
    RW --> RT["retrieve<br/>pgvector search, own company only"]
    RT --> GR["grade<br/>LLM keeps only helpful chunks"]
    GR -->|"nothing helpful, tries left"| RW
    GR -->|"helpful chunks"| GEN["generate<br/>streamed answer with citations"]
    GR -->|"nothing helpful, no tries left"| IDK["Reply: I don't know"]
```

More detail, including the upload pipeline and the layers of tenant isolation, is in
[docs/architecture.md](docs/architecture.md).

## Tech stack

| Area | Tools |
|---|---|
| Web app | React 19, TypeScript (strict), Vite, Tailwind CSS, TanStack Query, React Router, Radix UI |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2 (async), Alembic |
| Database and search | PostgreSQL 16, pgvector (HNSW index), Row-Level Security |
| AI | LangGraph, LiteLLM, Groq (gpt-oss-20b), fastembed (BAAI/bge-small-en-v1.5) |
| Background jobs | Celery, Redis |
| Storage | RustFS locally, Backblaze B2 in production (both S3-compatible), boto3 |
| Deployment | Docker (multi-stage, non-root), Caddy (automatic HTTPS), GitHub Container Registry, GitHub Actions, Azure VM, Neon Postgres |
| Security | argon2, JWT (PyJWT), Redis rate limiting, gitleaks |
| Quality | pytest, testcontainers, ruff, mypy, Vitest, Testing Library, ESLint, Prettier, GitHub Actions |

## Run it locally

You need **Docker Desktop**, **Python 3.12**, **Git** and a free **Groq API key**
([console.groq.com](https://console.groq.com) → API Keys).

```bash
git clone https://github.com/devashishpandey044-code/company-knowledge-bot.git
cd company-knowledge-bot
cp .env.example .env
```

Edit `.env`: set `LLM_API_KEY` to your Groq key and `JWT_SECRET` to a long random value:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the services, install the backend and create the tables:

```bash
docker compose up -d                 # PostgreSQL (pgvector), Redis, RustFS
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows (Git Bash): source .venv/Scripts/activate
pip install -e ".[dev]"
alembic upgrade head
```

Run the API and the worker in two terminals (both inside `backend/` with the venv active):

```bash
uvicorn app.main:app --reload --port 8000
celery -A app.workers.celery_app worker --loglevel=info --pool=solo
```

Start the web app in a third terminal (needs **Node.js 24 LTS**):

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**, create a workspace, and upload the sample files from
`evals/sample_company/`. The API documentation is at **http://localhost:8000/docs**.

## Deployment

Every merge to `main` is built into Docker images, tested together (the API must start with
real production settings, Caddy must serve the app with its security headers), published to
GitHub Container Registry and deployed to the server over SSH: migrations first, then the new
containers, then a live health check.

```
Browser ──HTTPS──▶ Caddy ──/api──▶ FastAPI ──▶ Neon Postgres (pgvector + RLS)
                   (web app)        │  └─────▶ Backblaze B2 (files) · Groq (LLM)
                                    └─ Redis (rate limits)
```

It runs for $0 on an Azure for Students VM with 1 GB of memory, so documents are processed
inside the API process instead of a separate worker ([why](docs/adr/005-single-server-deployment.md)).
The full setup, operations and troubleshooting: **[docs/deployment.md](docs/deployment.md)**.

## Tests and evaluation

```bash
cd frontend && npm test && cd ..             # web app tests (Vitest)
cd backend
pytest -v                                    # all 164 backend tests (Docker must be running)
python -m evaluation.retrieval_eval          # retrieval scores (no LLM needed)
python -m evaluation.answer_eval             # answer scores with the real LLM (~8 minutes)
```

## API overview

| Endpoint | What it does |
|---|---|
| `POST /api/v1/auth/signup`, `/login`, `/refresh`, `/logout`, `GET /me` | Accounts and tokens |
| `POST /api/v1/invites`, `GET`, `DELETE /{id}`, `/invites/preview`, `/invites/accept` | Invites |
| `GET /api/v1/members`, `PATCH /{user_id}`, `DELETE /{user_id}` | Team members and roles |
| `POST /api/v1/documents`, `GET`, `DELETE`, `/{id}/reprocess`, `/{id}/chunks` | Documents |
| `POST /api/v1/search` | Semantic search over your company's documents |
| `POST /api/v1/ask` | One question, one cited answer |
| `POST /api/v1/conversations`, `GET`, `DELETE`, `/{id}/messages` (SSE stream) | Chat with history |
| `GET /api/v1/usage` | Today's AI usage and remaining quota |

Full interactive documentation: `/docs` when the API is running.

## Project structure

```text
backend/
  app/
    api/v1/        HTTP endpoints (thin: validate, call a service, return)
    core/          settings, database + RLS session, auth dependencies, rate limiting
    models/        SQLAlchemy tables
    repositories/  database queries (always filtered by organization)
    services/      business logic: auth, documents, ingestion, ask, chat
    ingestion/     text extraction and chunking
    retrieval/     embeddings and vector search
    graph/         LangGraph retrieval loop (rewrite, retrieve, grade)
    llm/           versioned prompts, prompt building, citations
    llm_gateway/   LiteLLM client: retries, timeouts, fallback, streaming
    quotas/        AI rate limits and daily quotas
    storage/       S3-compatible file storage
    workers/       document queues: Celery (full setup) or inline (small server)
  alembic/         database migrations (including RLS policies)
  evaluation/      retrieval and answer evaluation scripts
  tests/           unit, integration and evaluation tests
  Dockerfile       production image (embedding model included, non-root)
frontend/
  src/
    components/    design system (ui/) and the app frame (layout/)
    features/      auth, overview, chat, documents and team: pages, data hooks and tests
    lib/           API client (tokens, refresh, upload progress), SSE parser, theme, helpers
  Dockerfile       production image: the built app inside Caddy
  Caddyfile        HTTPS, security headers, API proxy
deploy/            production Compose file, settings template, server setup and deploy scripts
evals/             golden dataset, fictional sample company, evaluation reports
docs/              architecture, deployment guide, ADRs and brand assets (logo)
infra/             database init script (monitoring config planned)
```

## Design decisions

- [ADR-001: RustFS instead of MinIO](docs/adr/001-rustfs-instead-of-minio.md)
- [ADR-002: Row-Level Security for tenant isolation](docs/adr/002-row-level-security-for-tenant-isolation.md)
- [ADR-003: Local embeddings with fastembed](docs/adr/003-local-embeddings-with-fastembed.md)
- [ADR-004: Two-level evaluation with a golden dataset](docs/adr/004-evaluation-strategy.md)
- [ADR-005: Deploy on one small server, with managed database and storage](docs/adr/005-single-server-deployment.md)

## Roadmap

- [x] Web app foundation: sign-in, sign-up, documents with upload and live status
- [x] Chat in the web app with streamed answers and clickable citations
- [x] Team management (invites, roles) and an overview dashboard
- [x] Automated deployment: tested Docker images, HTTPS, one-command rollback ([guide](docs/deployment.md))
- [ ] Public demo workspace with sample documents
- [ ] Observability: tracing (LangSmith), metrics and dashboards (Prometheus, Grafana)
- [ ] Hybrid search (keyword + vector) and re-ranking
- [ ] Larger golden dataset and an LLM-as-judge evaluation
- [ ] Embeddable chat widget and Slack integration

## License

[MIT](LICENSE)

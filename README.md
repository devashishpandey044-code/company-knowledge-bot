# Company Knowledge Bot
[![CI](https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/devashishpandey044-code/company-knowledge-bot/actions/workflows/ci.yml)

Production-grade multi-tenant RAG platform: companies upload their documents, employees ask questions and get answers with citations.

**Status:** 🚧 In active development (Week 1: foundation)

## Tech stack
FastAPI · PostgreSQL + pgvector · LangGraph · Celery + Redis · React + TypeScript · Docker

## Project structure
| Folder | Purpose |
|---|---|
| `backend/` | FastAPI app, RAG pipeline, workers, tests |
| `frontend/` | React + TypeScript web app |
| `widget/` | Embeddable chat widget |
| `evals/` | Golden dataset and evaluation scripts |
| `loadtests/` | Load-testing scripts and results |
| `infra/` | Docker, Nginx, monitoring config |
| `docs/` | Architecture docs and decision records (ADRs) |
| `scripts/` | Helper scripts |

## Run locally
```bash
cp .env.example .env      # create your local settings
docker compose up -d      # start PostgreSQL (pgvector), Redis and RustFS
docker compose ps         # check everything is running
```
- RustFS console: http://localhost:9001

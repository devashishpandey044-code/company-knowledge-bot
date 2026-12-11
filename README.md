# Company Knowledge Bot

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

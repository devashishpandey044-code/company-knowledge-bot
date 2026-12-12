# ADR-005: Deploy on one small server, with managed database and storage

**Status:** Accepted
**Date:** 2026-12-12

## Context

Cairn needs a public demo that costs nothing and runs reliably. The constraints:

- **Memory.** The API needs about 700 MB once the embedding model and LiteLLM are loaded.
  Free container hosts with 512 MB (Render, Koyeb) can't run it, and Hugging Face now charges
  for Docker Spaces.
- **No credit card.** That rules out Oracle Cloud's free VMs and most cloud trials.
- **Azure for Students** gives a free 1 GB VM (B2ats v2) for 12 months, no card required.

The full local setup runs a separate Celery worker. On a 1 GB server, a second process
loading the same model (another ~600 MB) would not fit.

## Decision

1. **One VM, three containers** with Docker Compose: Caddy (HTTPS and the web app), FastAPI,
   and Redis. Caddy is the only public entry point; the browser and API share one origin, so
   the refresh cookie stays `SameSite=Strict` and no CORS is needed.
2. **Inline document processing** (`DOCUMENT_QUEUE=inline`): the API processes uploads in a
   background task, one at a time, reusing its already-loaded model. Retries keep the same
   backoff as the Celery task (10 s, 20 s, 40 s). Celery stays the default everywhere else,
   behind the same `DocumentQueue` interface.
3. **State lives outside the server**: Postgres on **Neon** (pgvector, Row-Level Security,
   backups, scale-to-zero) in the same city as the VM, files on **Backblaze B2** through the
   existing S3 code. The VM can be rebuilt from scratch without losing data.
4. **Images are built by CI, not on the server**: GitHub Actions builds both images, runs them
   together as a smoke test, pushes them to GHCR tagged with the commit SHA, then deploys over
   SSH: pull, migrate, restart, health-check. Rollback is one command with the previous SHA.
5. **2 GB swap**: memory pages that are touched only at import time move to disk, so the API
   fits in 1 GB of RAM in practice.

## Consequences

- $0 per month, and no card needed for any service.
- A document that is processing while the API restarts isn't resumed; it stays "processing"
  until an admin presses Reprocess. Acceptable for a demo; with a bigger server we switch
  `DOCUMENT_QUEUE` back to `celery` and add the worker container, with no code changes.
- Processing a large document uses the CPU that also serves requests. Embedding runs in a
  worker thread, so the API stays responsive, but answers may be slower meanwhile.
- One server means no high availability. Docker restarts crashed containers, and the state
  that matters lives in managed services.
- The health check never touches the database, so Neon can scale to zero and stays inside
  its free compute hours.

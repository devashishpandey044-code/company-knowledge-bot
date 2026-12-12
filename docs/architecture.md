# Architecture

This page explains how Cairn works inside. For a quick overview, see the
[README](../README.md).

## 1. Uploading a document

The API only validates and stores the file, then answers immediately. The slow work
(reading, chunking, embedding) happens in a background worker.

```mermaid
sequenceDiagram
    actor Admin
    participant API as FastAPI
    participant S3 as RustFS / S3
    participant DB as PostgreSQL
    participant Q as Redis queue
    participant W as Celery worker

    Admin->>API: POST /documents (PDF, DOCX, TXT or MD)
    API->>API: check type (magic bytes), size, duplicate (SHA-256)
    API->>S3: save the file
    API->>DB: document row, status "queued"
    API->>Q: enqueue a processing job
    API-->>Admin: 201 Created (status: queued)
    W->>Q: take the job
    W->>DB: status "processing"
    W->>S3: read the file
    W->>W: extract text, clean, split into page-aware chunks
    W->>W: embed every chunk (fastembed, runs locally)
    W->>DB: save chunks + vectors, status "ready"
    Note over W: temporary errors are retried (10s, 20s, 40s)<br/>broken files are marked "failed" with a reason
```

## 2. Asking a question in a chat

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant G as LangGraph loop
    participant DB as PostgreSQL + pgvector
    participant LLM as LLM via LiteLLM

    User->>API: POST /conversations/{id}/messages
    API->>API: check token, rate limit and daily quota
    API->>DB: load the last messages of this chat
    API->>G: question + history
    G->>LLM: rewrite a follow-up into a standalone query
    G->>DB: vector search (this company only)
    G->>LLM: which chunks really help?
    G-->>API: helpful chunks (after at most 2 searches)
    API->>LLM: answer from these numbered sources
    LLM-->>User: answer streamed piece by piece (SSE "token" events)
    API->>DB: save question + answer together
    API-->>User: "done" event with the citations
```

If no helpful chunk is found, the API replies "I don't know based on the available
documents." without asking the LLM to write anything. If the rewrite or grade step fails,
the loop falls back to plain search instead of failing the request.

## 3. Keeping companies apart

Tenant isolation is enforced in several independent layers, so one mistake can't leak data:

| Layer | How it works |
|---|---|
| Signed token | The organization id comes only from the JWT, never from the request body or URL |
| Application queries | Every repository query filters by `org_id` |
| Database (Row-Level Security) | The app connects as `kb_app`, a non-superuser. A policy on every tenant table only shows rows whose `org_id` matches the organization set for the current transaction; with no organization set, no rows are visible |
| Private chats | Conversations are also filtered by user, and other people get 404 |
| LLM prompts | Only the asking company's chunks are ever sent to the model |
| Tests | Integration tests prove that another company's documents, chunks, members and chats can't be read |

## 4. Data model

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ MEMBERSHIPS : has
    USERS ||--o{ MEMBERSHIPS : has
    ORGANIZATIONS ||--o{ INVITATIONS : sends
    USERS ||--o{ REFRESH_TOKENS : owns
    ORGANIZATIONS ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ CHUNKS : "split into"
    ORGANIZATIONS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ CONVERSATIONS : starts
    CONVERSATIONS ||--o{ MESSAGES : contains
```

`chunks.embedding` is a `vector(384)` column with an HNSW index for fast cosine search.

## 5. Protecting cost and availability

- **Per-user rate limit**: at most 10 AI questions per minute (Redis counter)
- **Per-company daily quota**: at most 200 AI questions per day, visible at `GET /usage`
- **LLM gateway**: retries, a timeout and an optional fallback provider
- **Fail open on Redis errors**: a cache outage doesn't stop people from working

## 6. Measuring quality

See [ADR-004](adr/004-evaluation-strategy.md): a retrieval quality gate runs in CI on every
pull request, and an answer evaluation with the real LLM produces a report in
[`evals/reports/`](../evals/reports/).

## 7. Running in production

See [deployment.md](deployment.md) and [ADR-005](adr/005-single-server-deployment.md): one
small VM runs Caddy, the API and Redis with Docker Compose; Postgres (Neon) and file storage
(Backblaze B2) are managed services. Documents are processed inside the API process there
(`DOCUMENT_QUEUE=inline`), because a second process with its own copy of the model would not
fit in 1 GB of memory.

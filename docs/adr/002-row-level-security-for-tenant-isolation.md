# ADR-002: Use PostgreSQL Row-Level Security as a second layer of tenant isolation

**Status:** Accepted · **Date:** 2026-12-11

## Context
Every company's data lives in shared tables, separated by an `org_id` column.
Application code filters by `org_id`, but a single forgotten filter would leak
one company's data to another.

## Decision
- Enable Row-Level Security on every table with an `org_id` column.
- The app connects as a normal database user (`kb_app`); superusers bypass RLS.
- Each transaction sets `app.current_org_id` from the signed access token.
- With no organization set, no rows are visible (fail closed).
- Only authentication flows (signup, login, refresh, logout, accepting invites)
  switch on `app.bypass_rls`, because they must look up data before the
  organization is known.

## Consequences
- A missing `WHERE org_id = ...` can no longer leak data; it returns nothing instead.
- Migrations need a separate owner connection (`MIGRATIONS_DATABASE_URL`).
- Every new tenant table must be added to RLS in its migration.
- Integration tests run as `kb_app`, so they exercise the real policies.

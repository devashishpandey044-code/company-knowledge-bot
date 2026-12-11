"""add app role and row level security

Revision ID: 5f1a2b3c4d5e
Revises: 283feda20f6a
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from app.core.config import get_settings

revision: str = "5f1a2b3c4d5e"
down_revision: str | None = "283feda20f6a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Every table that has an org_id column gets the same rule
TENANT_TABLES = ("memberships", "invitations", "refresh_tokens")

# A row is visible/writable only if bypass mode is on (auth flows only),
# or its org_id matches the organization set for the current transaction.
# If no organization is set, NULLIF turns '' into NULL and NO rows match (fail closed).
POLICY = (
    "(current_setting('app.bypass_rls', true) = 'on' "
    "OR org_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid)"
)


def upgrade() -> None:
    password = get_settings().app_db_password.replace("'", "''")

    # 1. A normal (non-superuser) login for the app. Superusers ignore RLS.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kb_app') THEN
                CREATE ROLE kb_app LOGIN PASSWORD '{password}';
            END IF;
        END
        $$;
        """
    )

    # 2. kb_app may read and write data, but not change table structures
    op.execute("GRANT USAGE ON SCHEMA public TO kb_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kb_app")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kb_app"
    )

    # 3. Turn on Row-Level Security with one policy per tenant table
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING {POLICY} WITH CHECK {POLICY}"
        )


def downgrade() -> None:
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM kb_app"
    )
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM kb_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM kb_app")
    # The kb_app role itself is kept: dropping roles can affect other databases

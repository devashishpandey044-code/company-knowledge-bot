"""Row-Level Security: the DATABASE blocks other companies' rows, even with no WHERE filter."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from tests.integration.helpers import ME_URL, auth_header, signup

pytestmark = pytest.mark.integration


def _org_id(client: TestClient, access_token: str) -> str:
    org_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["org_id"]
    return org_id


def _run_sql_as_app(database_url: str, sql: str, *, tenant_org_id: str | None) -> int:
    """Connect as kb_app (like the app does), optionally set a tenant, and run a count query."""

    async def run() -> int:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                if tenant_org_id is not None:
                    await connection.execute(
                        text("SELECT set_config('app.current_org_id', :org_id, false)"),
                        {"org_id": tenant_org_id},
                    )
                result = await connection.execute(text(sql))
                return int(result.scalar_one())
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_without_a_tenant_no_rows_are_visible(client: TestClient, database_url: str) -> None:
    signup(client)  # make sure at least one membership exists

    count = _run_sql_as_app(database_url, "SELECT count(*) FROM memberships", tenant_org_id=None)

    assert count == 0  # fail closed: no tenant set = nothing visible


def test_a_query_with_no_filter_only_sees_its_own_company(
    client: TestClient, database_url: str
) -> None:
    acme_org = _org_id(client, signup(client, org_name="Acme")["access_token"])
    _org_id(client, signup(client, org_name="Globex")["access_token"])

    # Deliberately NO "WHERE org_id = ..." in this query: like a developer forgetting the filter
    count = _run_sql_as_app(
        database_url, "SELECT count(*) FROM memberships", tenant_org_id=acme_org
    )

    assert count == 1  # only Acme's owner, even though many companies exist


def test_asking_for_another_company_explicitly_returns_nothing(
    client: TestClient, database_url: str
) -> None:
    acme_org = _org_id(client, signup(client, org_name="Acme")["access_token"])
    globex_org = _org_id(client, signup(client, org_name="Globex")["access_token"])

    count = _run_sql_as_app(
        database_url,
        f"SELECT count(*) FROM memberships WHERE org_id = '{globex_org}'",
        tenant_org_id=acme_org,
    )

    assert count == 0  # Acme's transaction can't see Globex rows, even when asking directly

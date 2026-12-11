"""Checks that all models are registered with SQLAlchemy."""

from app.models import Base, Role


def test_core_tables_are_registered() -> None:
    assert {"users", "organizations", "memberships"} <= set(Base.metadata.tables)


def test_membership_has_org_id_column() -> None:
    assert "org_id" in Base.metadata.tables["memberships"].columns


def test_roles_are_fixed() -> None:
    assert [role.value for role in Role] == ["owner", "admin", "member"]

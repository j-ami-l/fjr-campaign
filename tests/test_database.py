import pytest

import app.models  # noqa: F401
from app.db import Base, get_engine, normalize_database_url


def test_normalize_database_url_handles_neon_format() -> None:
    """Neon URLs with postgresql:// and sslmode=require normalize for asyncpg."""
    raw = "postgresql://user:pass@ep-cool.neon.tech/neondb?sslmode=require&channel_binding=require"
    normalized = normalize_database_url(raw)
    assert normalized == "postgresql+asyncpg://user:pass@ep-cool.neon.tech/neondb?ssl=require"


def test_normalize_database_url_preserves_asyncpg_ssl() -> None:
    """Already-normalized asyncpg URLs remain unchanged."""
    raw = "postgresql+asyncpg://user:pass@host/db?ssl=require"
    assert normalize_database_url(raw) == raw


def test_get_engine_requires_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_engine raises a clear RuntimeError when DATABASE_URL is empty."""
    import app.db as db_module

    monkeypatch.setattr(db_module, "_engine", None)
    monkeypatch.setenv("DATABASE_URL", "")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="DATABASE_URL"):
            get_engine()
    finally:
        get_settings.cache_clear()


def test_models_tables_and_constraints() -> None:
    """All required tables, primary keys, foreign keys, and unique constraints exist."""
    tables = Base.metadata.tables
    assert set(tables.keys()) == {"users", "polls", "votes"}

    users_pk = [col.name for col in tables["users"].primary_key.columns]
    assert users_pk == ["telegram_id"]

    polls_constraints = {
        tuple(sorted(c.columns.keys()))
        for c in tables["polls"].constraints
        if c.__class__.__name__ == "UniqueConstraint"
    }
    assert ("chat_id", "prayer_date") in polls_constraints
    assert ("telegram_poll_id",) in polls_constraints

    votes_pk = [col.name for col in tables["votes"].primary_key.columns]
    assert votes_pk == ["user_id", "poll_id"]
    votes_fks = {
        f"{fk.column.table.name}.{fk.column.name}"
        for fk in tables["votes"].foreign_keys
    }
    assert votes_fks == {"users.telegram_id", "polls.id"}

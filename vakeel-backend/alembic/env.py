"""Alembic migration environment.

Runs migrations with a synchronous psycopg2 engine even though the app itself
talks to Postgres via asyncpg — Alembic's autogenerate/compare machinery is
sync-only, so we swap the driver in the URL for migration purposes only.
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import get_settings
from app.models.database import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _sync_database_url() -> str:
    # DATABASE_URL is the app's least-privilege runtime role (no DDL rights)
    # — migrations need real schema-altering privileges, so this prefers
    # MIGRATIONS_DATABASE_URL when set (see docker-compose.yml) and only
    # falls back to DATABASE_URL for environments that haven't split the two
    # roles yet (e.g. CI, which just uses one superuser Postgres role).
    url = os.environ.get("MIGRATIONS_DATABASE_URL") or get_settings().DATABASE_URL
    return url.replace("+asyncpg", "+psycopg2")


def run_migrations_offline() -> None:
    """Run migrations without a live DB connection (emits SQL to stdout)."""
    context.configure(
        url=_sync_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database connection."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = _sync_database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

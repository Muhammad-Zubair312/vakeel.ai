#!/bin/bash
# Runs once, automatically, the first time the postgres container initializes
# an empty data directory (docker-entrypoint-initdb.d convention) — it does
# NOT re-run against an already-initialized volume. If you're retrofitting
# this onto an existing deployment, apply the SQL below by hand instead.
#
# Creates a least-privilege runtime role: SELECT/INSERT/UPDATE/DELETE only,
# no DROP/CREATE/ALTER/TRUNCATE. Migrations (which need real DDL rights)
# keep running as $POSTGRES_USER — see MIGRATIONS_DATABASE_URL in
# docker-compose.yml and alembic/env.py.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE ROLE vakeel_app WITH LOGIN PASSWORD '$POSTGRES_APP_PASSWORD';
    GRANT CONNECT ON DATABASE $POSTGRES_DB TO vakeel_app;
    GRANT USAGE ON SCHEMA public TO vakeel_app;
    GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vakeel_app;
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vakeel_app;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vakeel_app;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO vakeel_app;
EOSQL

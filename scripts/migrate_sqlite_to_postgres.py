"""One-off copy of real data from the SQLite dev DB into PostgreSQL.

Run this INSIDE the backend container (it needs both the mounted SQLite file at
/app/data/app.db and network access to the postgres service), after `alembic upgrade
head` has already created the schema on the Postgres side:

    docker compose exec backend python scripts/migrate_sqlite_to_postgres.py

Copies every table in Base.metadata (i.e. everything Alembic manages) in
foreign-key-safe order, preserving primary keys, then resets each table's Postgres
sequence so new rows created by the app afterward don't collide with copied IDs.
Destructive on the Postgres side: TRUNCATEs every target table first, so this is
meant to run once against a schema that only has fixture/seed data (or is empty) —
not to merge into a Postgres DB you already have real data in.

Deliberately skips `user_onboarding` — a legacy table pre-dating the current models,
not part of Base.metadata/Alembic (see alembic/env.py's _UNMANAGED_TABLES), containing
partially-PII user records unrelated to the app's current schema.
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from src.db import models  # noqa: F401  (registers all model classes on Base.metadata)
from src.db.base import Base

SQLITE_URL = "sqlite+aiosqlite:////app/data/app.db"


async def migrate(postgres_url: str) -> None:
    sqlite_engine = create_async_engine(SQLITE_URL)
    postgres_engine = create_async_engine(postgres_url)

    tables = Base.metadata.sorted_tables  # topologically sorted by FK dependency

    async with postgres_engine.begin() as pg_conn:
        for table in reversed(tables):
            await pg_conn.execute(table.delete())

    async with sqlite_engine.connect() as sqlite_conn:
        for table in tables:
            rows = (await sqlite_conn.execute(select(table))).mappings().all()
            if not rows:
                print(f"  {table.name}: 0 rows, skipped")
                continue
            async with postgres_engine.begin() as pg_conn:
                await pg_conn.execute(table.insert(), [dict(row) for row in rows])
                if "id" in table.c:
                    # Rows were inserted with explicit ids, so the table's auto-increment
                    # sequence is still at its start — advance it past the copied ids or
                    # the app's next INSERT would collide with one of them.
                    await pg_conn.exec_driver_sql(
                        f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "
                        f"(SELECT MAX(id) FROM {table.name}))"
                    )
            print(f"  {table.name}: {len(rows)} rows copied")

    await sqlite_engine.dispose()
    await postgres_engine.dispose()


if __name__ == "__main__":
    from src.config import get_settings

    settings = get_settings()
    if not settings.database_url.startswith("postgresql"):
        raise SystemExit(
            "DATABASE_URL is not a postgresql:// URL — this script must run with the "
            "container's Postgres-pointed environment (e.g. `docker compose exec backend ...`)."
        )
    print(f"Migrating SQLite -> {settings.database_url}")
    asyncio.run(migrate(settings.database_url))
    print("Done.")

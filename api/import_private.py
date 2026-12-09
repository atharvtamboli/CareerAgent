"""Import a verified SQLite backup into empty PostgreSQL private tables."""

import argparse
import asyncio
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import MetaData, Table, func, select, text
from sqlalchemy.ext.asyncio import create_async_engine

TABLES = (
    "accounts", "deleted_accounts", "google_identities", "profiles", "profile_revisions",
    "resume_pending", "job_feedback", "career_alerts", "alert_reads", "alert_preferences",
    "job_reminders", "import_consent", "import_audit", "private_opportunities", "applications",
    "application_versions", "application_events", "application_followups", "application_context",
    "learning_plans", "learning_tasks",
)
SEQUENCED = ("profile_revisions", "applications", "application_versions",
             "application_events", "learning_plans", "learning_tasks")
SCHEMA = "career_private"


async def run(source, url):
    engine = create_async_engine(url, echo=False, hide_parameters=True)
    try:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as old:
            old.row_factory = sqlite3.Row
            old.execute("BEGIN")
            existing = {row[0] for row in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"accounts", "profiles"}.issubset(existing):
                raise ValueError("Source must be a CareerAgent private SQLite backup")
            async with engine.begin() as new:
                await new.execute(text("SELECT pg_advisory_xact_lock(421081077)"))
                metadata = MetaData()
                tables = await new.run_sync(
                    lambda conn: [Table(name, metadata, schema=SCHEMA, autoload_with=conn)
                                  for name in TABLES]
                )
                await new.execute(text("LOCK TABLE " + ",".join(
                    f"{SCHEMA}.{name}" for name in TABLES) + " IN SHARE ROW EXCLUSIVE MODE"))
                for table in tables:
                    if await new.scalar(select(func.count()).select_from(table)):
                        raise ValueError("The PostgreSQL private tables must be empty")

                counts = {}
                for table in tables:
                    counts[table.name] = 0
                    if table.name not in existing:
                        continue
                    columns = ",".join(f'"{column.name}"' for column in table.columns)
                    rows = old.execute(f'SELECT {columns} FROM "{table.name}"')
                    while batch := rows.fetchmany(500):
                        await new.execute(table.insert(), [dict(row) for row in batch])
                        counts[table.name] += len(batch)
                    if await new.scalar(select(func.count()).select_from(table)) != counts[table.name]:
                        raise ValueError(f"Row count mismatch in {table.name}")
                    if table.name in SEQUENCED:
                        maximum = await new.scalar(select(func.max(table.c.id)))
                        if maximum is not None and maximum > 0:
                            await new.execute(text(f"ALTER TABLE {SCHEMA}.{table.name} ALTER COLUMN id "
                                                   f"RESTART WITH {maximum + 1}"))
                invalid_context = await new.scalar(text("""SELECT count(*)
                    FROM career_private.application_context AS context
                    JOIN career_private.applications AS application ON application.id=context.application
                    LEFT JOIN career_private.profile_revisions AS revision ON revision.id=context.profile_revision
                    WHERE context.profile_revision IS NOT NULL
                      AND revision.owner IS DISTINCT FROM application.owner"""))
                if invalid_context:
                    raise ValueError("Application context refers to a missing or different owner's profile revision")
                return counts
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--confirm-empty-target", action="store_true", required=True)
    args = parser.parse_args()
    try:
        counts = asyncio.run(run(args.source, os.environ["DATABASE_URL"]))
    except Exception as exc:
        parser.exit(1, f"Migration failed ({type(exc).__name__}). Transaction rolled back.\n")
    for table, count in counts.items():
        print(f"{table}: {count}")

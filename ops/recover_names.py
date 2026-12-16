"""Retry only missing-name rejections, at most 60 per call."""

import os
import psycopg
from psycopg.rows import dict_row
from worker.catalogue import save
from worker.review import run

if __name__ == "__main__":
    with psycopg.connect(
        os.environ["DATABASE_URL"].replace("+asyncpg", ""),
        row_factory=dict_row,
        autocommit=True,
    ) as db:
        if not db.execute("SELECT pg_try_advisory_lock(815924) AS ok").fetchone()["ok"]:
            raise RuntimeError("another worker is running")
        run(db, 60, recover=True, ingest=save)

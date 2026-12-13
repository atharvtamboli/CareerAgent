"""Import a consistent local catalogue snapshot into the staging Postgres database."""

import argparse
import asyncio
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def run(source):
    engine = create_async_engine(os.environ["DATABASE_URL"])
    statement = text("""INSERT INTO catalogue_jobs(company,id,title,location,url,description,seen,active)
        VALUES (:company,:id,:title,:location,:url,:description,:seen,:active)
        ON CONFLICT(company,id) DO UPDATE SET title=excluded.title,location=excluded.location,
        url=excluded.url,description=excluded.description,seen=excluded.seen,active=excluded.active""")
    try:
        with closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        ) as old:
            old.row_factory = sqlite3.Row
            old.execute("BEGIN")
            rows = old.execute(
                "SELECT company,id,title,location,url,description,seen,active FROM jobs"
            )
            async with engine.begin() as new:
                while batch := rows.fetchmany(500):
                    await new.execute(
                        statement,
                        [dict(dict(row), active=bool(row["active"])) for row in batch],
                    )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    asyncio.run(run(parser.parse_args().source))

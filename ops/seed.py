"""Synthetic listings for an isolated development stack only."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from pilot.career import initialize, record


def seed(path):
    stamp = datetime.now(timezone.utc).isoformat()
    url = os.environ["DATABASE_URL"].replace("+asyncpg", "")
    with closing(sqlite3.connect(path)) as old, psycopg.connect(url) as db:
        initialize(old)
        rows = [
            ("Acorn Labs", "Software Engineer Intern", "Bengaluru"),
            ("Birch", "Platform Engineer", "Pune"),
            ("Harbor", "Product Designer", "Mumbai"),
        ]
        for i, (company, title, location) in enumerate(rows):
            name = "Demo - " + company
            link = f"https://example.org/fixture/{i}"
            desc = "Synthetic listing for testing. Python. Applicants must be graduating in 2028."
            record(old, name, {str(i): (title, location, link, desc)}, None, stamp)
            db.execute(
                """INSERT INTO catalogue_jobs VALUES(%s,%s,%s,%s,%s,%s,%s,true)
                ON CONFLICT(company,id) DO UPDATE SET seen=excluded.seen,active=true""",
                (name, str(i), title, location, link, desc, stamp),
            )


if __name__ == "__main__":
    if os.environ.get("CAREER_ENV") != "development":
        raise SystemExit("Only seed a development database")
    seed(Path(os.environ.get("PILOT_DATA", "/data")) / "demo-only.sqlite")

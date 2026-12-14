"""Rehearse the public catalogue migration against an empty disposable database."""

import asyncio
import os
from datetime import datetime, timedelta, timezone
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


@unittest.skipUnless(
    os.getenv("CAREER_TEST_DATABASE_URL"), "requires disposable PostgreSQL"
)
class PostgresCatalogueTest(unittest.TestCase):
    def test_import_retry_and_page(self):
        from unittest.mock import patch
        from alembic import command
        from alembic.config import Config
        from api.import_catalogue import run
        from api.main import create_api
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import create_async_engine

        url = os.environ["CAREER_TEST_DATABASE_URL"]
        # Inside the worker's 7-day freshness window on any run date.
        seen = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

        async def ensure_empty():
            engine = create_async_engine(url)
            try:
                async with engine.connect() as db:
                    tables = await db.scalar(
                        text(
                            "SELECT count(*) FROM information_schema.tables WHERE table_schema=current_schema()"
                        )
                    )
                    self.assertEqual(
                        tables,
                        0,
                        "Select an empty disposable database for the rehearsal.",
                    )
            finally:
                await engine.dispose()

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, DATABASE_URL=url),
        ):
            asyncio.run(ensure_empty())
            command.upgrade(Config("alembic.ini"), "head")
            source = Path(folder) / "catalogue.sqlite"
            db = sqlite3.connect(source)
            try:
                db.execute(
                    "CREATE TABLE jobs(company,id,title,location,url,description,seen,active)"
                )
                db.executemany(
                    "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)",
                    [
                        (
                            "A",
                            "1",
                            "Intern",
                            "India",
                            "https://example.org/1",
                            "Python",
                            seen,
                            1,
                        ),
                        (
                            "A",
                            "2",
                            "Engineer",
                            "India",
                            "https://example.org/2",
                            "Go",
                            seen,
                            1,
                        ),
                    ],
                )
                db.commit()
                asyncio.run(run(source))
                db.execute("UPDATE jobs SET active=0 WHERE id='1'")
                db.commit()
                asyncio.run(run(source))
            finally:
                db.close()
            with TestClient(create_api(source)) as client:
                data = client.get("/api/v1/openings", params={"q": "India"}).json()
                self.assertEqual([j["id"] for j in data["items"]], ["2"])
                self.assertIsNone(data["next_cursor"])
            import psycopg
            from psycopg.rows import dict_row
            from api.snapshot import legacy, reconcile, backup, restore, read
            from pilot.profile_app import create_app
            from contextlib import closing

            private = Path(folder) / "students.sqlite"
            create_app(private, "synthetic", source)
            with closing(sqlite3.connect(private)) as old, old:
                for i in (1, 2):
                    old.execute(
                        "INSERT INTO accounts VALUES(?,?,?)",
                        (i, f"user{i}@example.test", "fixture"),
                    )
                    old.execute(
                        "INSERT INTO profiles(owner,fields) VALUES(?,?)", (i, "{}")
                    )
                    old.execute(
                        "INSERT INTO applications(id,owner,title) VALUES(?,?,?)",
                        (i, i, f"Kit {i}"),
                    )
                    old.execute(
                        "INSERT INTO application_versions(id,application,resume,reviewed,created) VALUES(?,?,?,1,'2026')",
                        (i, i, f"Student {i}"),
                    )
            data = legacy([private])
            with psycopg.connect(
                url.replace("+asyncpg", ""), autocommit=True, row_factory=dict_row
            ) as pg:
                trial = reconcile(pg, data, True)
                self.assertFalse(read(pg, "accounts"))
                self.assertEqual(reconcile(pg, data), trial)
                self.assertEqual(reconcile(pg, data), trial)
                self.assertEqual(trial["application_versions"][0], 2)
                target = Path(folder) / "backup.snapshot"
                backup(pg, target)
                pg.execute("DELETE FROM accounts WHERE id=1")
                self.assertEqual(
                    [v["resume"] for v in read(pg, "application_versions")],
                    ["Student 2"],
                )
                pg.execute("DELETE FROM accounts")
                pg.execute("DELETE FROM catalogue_jobs")
                result = restore(pg, target)
                self.assertEqual(result["accounts"], trial["accounts"])
                self.assertEqual(
                    result["application_versions"], trial["application_versions"]
                )
                data["accounts"][0]["email"] = "changed@example.test"
                with self.assertRaises(ValueError):
                    reconcile(pg, data)
                self.assertEqual(restore(pg, target), result)

                from soak import simulate

                pg.execute(
                    "UPDATE profiles SET confirmed=1,fields=%s",
                    ('{"skills":"Python"}',),
                )
                simulate(self, pg)
                pg.execute(
                    "UPDATE catalogue_jobs SET active=true WHERE company='A' AND id='2'"
                )
            from workspace_checks import exercise

            with TestClient(create_api(source), raise_server_exceptions=True) as client:
                exercise(self, client)

            def check_journey_columns(expected):
                with psycopg.connect(url.replace("+asyncpg", "")) as db:
                    columns = db.execute(
                        """SELECT column_name FROM information_schema.columns
                        WHERE table_schema = current_schema()
                        AND ((table_name = 'catalogue_jobs' AND column_name = 'posted_at')
                          OR (table_name = 'alert_preferences' AND column_name IN ('progress', 'journey'))
                          OR (table_name = 'career_alerts' AND column_name = 'desktop_claimed'))"""
                    ).fetchall()
                    self.assertEqual({row[0] for row in columns}, expected)
                    self.assertGreater(db.execute("SELECT count(*) FROM catalogue_jobs").fetchone()[0], 0)

            config = Config("alembic.ini")
            journey_columns = {"posted_at", "progress", "journey", "desktop_claimed"}
            check_journey_columns(journey_columns)
            command.downgrade(config, "0003_billing")
            check_journey_columns(set())
            command.upgrade(config, "head")
            check_journey_columns(journey_columns)

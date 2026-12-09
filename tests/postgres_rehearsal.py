"""Rehearse the public catalogue migration against an empty disposable database."""
import asyncio
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


@unittest.skipUnless(os.getenv("CAREER_TEST_DATABASE_URL"), "requires disposable PostgreSQL")
class PostgresCatalogueTest(unittest.TestCase):
    def test_import_retry_and_page(self):
        from unittest.mock import patch
        from alembic import command
        from alembic.config import Config
        from api.import_catalogue import run
        from api.import_private import run as import_private
        from api.main import create_api
        from profile_app import create_app
        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError
        from sqlalchemy.ext.asyncio import create_async_engine

        url=os.environ["CAREER_TEST_DATABASE_URL"]
        async def ensure_empty():
            engine=create_async_engine(url)
            try:
                async with engine.connect() as db:
                    tables=await db.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema=current_schema()"))
                    self.assertEqual(tables,0,"Select an empty disposable database for the rehearsal.")
            finally:
                await engine.dispose()

        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,DATABASE_URL=url):
            asyncio.run(ensure_empty())
            command.upgrade(Config("alembic.ini"),"head")
            source=Path(folder)/"catalogue.sqlite"
            db=sqlite3.connect(source)
            try:
                db.execute("CREATE TABLE jobs(company,id,title,location,url,description,seen,active)")
                db.executemany("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)",[
                    ("A","1","Intern","India","https://example.org/1","Python","2026-12-07",1),
                    ("A","2","Engineer","India","https://example.org/2","Go","2026-12-07",1)])
                db.commit()
                asyncio.run(run(source))
                db.execute("UPDATE jobs SET active=0 WHERE id='1'")
                db.commit()
                asyncio.run(run(source))
            finally:
                db.close()
            with TestClient(create_api(source)) as client:
                data=client.get("/api/v1/openings",params={"q":"India"}).json()
                self.assertEqual([j["id"] for j in data["items"]],["2"])
                self.assertIsNone(data["next_cursor"])
                detail = client.get("/api/v1/openings/detail", params={"company":"A","job_id":"2"})
                self.assertEqual(detail.status_code, 200)
                self.assertEqual(detail.json()["description"], "Go")
                self.assertEqual(client.get("/api/v1/openings/detail", params={"company":"A","job_id":"1"}).status_code, 404)
            private = Path(folder) / "profiles.sqlite"
            create_app(private, "synthetic", source)
            from contextlib import closing
            with closing(sqlite3.connect(private)) as private_db, private_db:
                private_db.execute("INSERT INTO accounts VALUES (7,'demo@example.test','synthetic-hash')")
                private_db.execute("INSERT INTO profiles VALUES (7,'{}','sample',1)")
                private_db.execute("INSERT INTO applications(id,owner,title) VALUES (101,7,'Engineer')")
                private_db.execute("INSERT INTO applications(id,owner,title) VALUES (102,8,'Orphan')")
            with self.assertRaises(IntegrityError):
                asyncio.run(import_private(private, url))
            with closing(sqlite3.connect(private)) as private_db, private_db:
                private_db.execute("DELETE FROM applications WHERE id=102")
            counts = asyncio.run(import_private(private, url))
            self.assertEqual((counts["profiles"], counts["applications"]), (1, 1))
            with self.assertRaises(ValueError):
                asyncio.run(import_private(private, url))

            async def check_private():
                engine = create_async_engine(url)
                try:
                    async with engine.begin() as db:
                        row = (await db.execute(text("""SELECT a.owner,a.title,p.evidence
                            FROM career_private.applications a JOIN career_private.profiles p ON p.owner=a.owner"""))).one()
                        self.assertEqual(tuple(row), (7, "Engineer", "sample"))
                        self.assertGreater(await db.scalar(text("""INSERT INTO career_private.applications(owner,status)
                            VALUES(7,'Preparing') RETURNING id""")), 101)
                        await db.execute(text("DELETE FROM career_private.accounts WHERE id=7"))
                        self.assertEqual(await db.scalar(text("SELECT count(*) FROM career_private.applications")), 0)
                finally:
                    await engine.dispose()

            asyncio.run(check_private())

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
        from api.main import create_api
        from sqlalchemy import text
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

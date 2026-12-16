import os
import unittest
from unittest.mock import patch

import psycopg
from psycopg.rows import dict_row

from worker.boards import parse, public
from worker.catalogue import save
from worker.review import REV, run


class Registry(unittest.TestCase):
    def test_partial(self):
        with self.assertRaises(ValueError):
            parse("greenhouse", {"jobs": [], "meta": {"total": 1}})
        with self.assertRaises(ValueError):
            public("https://127.0.0.1/")
        with self.assertRaises(ValueError):
            public("file:///tmp")
        self.assertEqual(parse("lever", []), [])

    @unittest.skipUnless(
        os.getenv("REGISTRY_TEST_DB"), "requires migrated test database"
    )
    def test_lifecycle(self):
        with (
            psycopg.connect(os.environ["REGISTRY_TEST_DB"], row_factory=dict_row) as db,
            db.transaction(force_rollback=True),
        ):
            db.execute("UPDATE sources SET status='rejected'")
            db.execute(
                """INSERT INTO sources(platform,slug,policy,upstream_rev)
                VALUES('lever','testfixture','test',%s)""",
                (REV,),
            )
            with patch("worker.boards.public"):
                rows = parse(
                    "lever",
                    [
                        dict(
                            id="42",
                            text="Engineer",
                            categories={},
                            hostedUrl="https://example.org/job",
                        )
                    ],
                )

            rows[0]["company"] = "Fixture"

            def good(*args):
                return "https://example.org", rows

            def fail(*args):
                raise ValueError

            def active():
                return db.execute(
                    "SELECT active FROM catalogue_jobs WHERE id='lever:testfixture:42'"
                ).fetchone()["active"]

            run(db, 1, None, good)
            run(db, 1, save, good)
            self.assertTrue(active())
            db.execute("UPDATE source_health SET next_run=now()")
            run(db, 1, save, fail)
            self.assertTrue(active())
            db.execute("UPDATE source_health SET next_run=now()")
            rows.clear()
            run(db, 1, save, good)
            self.assertFalse(active())

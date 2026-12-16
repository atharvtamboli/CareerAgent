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

            for policy, returned, reason in (
                ("India:Example", "Other", "company mismatch"),
                ("India:Example", None, "company mismatch"),
            ):
                rows[0]["company"] = returned
                db.execute(
                    "UPDATE sources SET policy=%s,status='pending' WHERE slug='testfixture'",
                    (policy,),
                )
                db.execute("UPDATE source_health SET next_run=now()")
                run(db, 1, None, good, ingest=save)
                result = db.execute(
                    "SELECT status,error FROM sources JOIN source_health ON source_id=id WHERE slug='testfixture'"
                ).fetchone()
                self.assertEqual(result, dict(status="rejected", error=reason))
            db.execute(
                "UPDATE sources SET policy='test',status='pending' WHERE slug='testfixture'"
            )
            db.execute("UPDATE source_health SET next_run=now()")
            rows[0]["company"] = "Fixture"
            run(db, 1, None, good, ingest=save)
            self.assertTrue(active())
            db.execute("UPDATE source_health SET next_run=now()")
            run(db, 1, save, good)
            self.assertTrue(active())
            db.execute("UPDATE source_health SET next_run=now()")
            run(db, 1, save, fail)
            self.assertTrue(active())
            db.execute("UPDATE source_health SET next_run=now()")
            rows.clear()
            run(db, 1, save, good)
            self.assertFalse(active())
            db.execute("UPDATE sources SET status='pending' WHERE slug='testfixture'")
            db.execute("UPDATE source_health SET next_run=now()")
            rows.append(
                dict(
                    id="99",
                    title="Role",
                    location="Unknown",
                    url="https://example.org/99",
                    employment=None,
                    description="",
                    posted_at=None,
                    remote=False,
                    apply_url=None,
                )
            )
            run(db, 1, None, good, ingest=save)
            self.assertEqual(
                db.execute(
                    "SELECT status,name_verified,company FROM sources WHERE slug='testfixture'"
                ).fetchone(),
                dict(status="approved", name_verified=False, company=None),
            )

from datetime import datetime, timezone, timedelta
import tracemalloc
from pilot.career import Posting
from worker.runner import tick


def simulate(t, db):
    start = 1800000000
    results = []

    def pull(company):
        if len(results) == 2:
            raise OSError
        return {
            "1": Posting("Engineer", "India", "https://example.org/role", "Python", {})
        }

    tracemalloc.start()
    for minute in range(0, 72 * 60, 5):
        result = tick(db, {"Synthetic"}, lambda: start + 60 * minute, pull)
        if result:
            results.append(result)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(
        "72h synthetic",
        len(results),
        "attempts",
        sum(not ok for ok, _ in results),
        "errors, peak bytes",
        peak,
        "max lag s",
        max(lag for _, lag in results),
    )
    t.assertGreaterEqual(len(results), 13)
    t.assertEqual(sum(not ok for ok, _ in results), 1)
    t.assertTrue(results[-1][0])
    t.assertEqual(
        db.execute(
            "SELECT count(*) n FROM career_alerts WHERE company='Synthetic'"
        ).fetchone()["n"],
        2,
    )

    # Stop after the lease commits, before any fetched rows are written.
    def crash(company):
        raise InterruptedErrorForTest()

    class InterruptedErrorForTest(Exception):
        pass

    clock = start + 72 * 3600 + 3600
    with t.assertRaises(InterruptedErrorForTest):
        tick(db, {"Synthetic"}, lambda: clock, crash)
    t.assertIsNone(tick(db, {"Synthetic"}, lambda: clock + 299, pull))
    t.assertTrue(tick(db, {"Synthetic"}, lambda: clock + 301, pull)[0])
    t.assertEqual(
        db.execute(
            "SELECT count(*) n FROM career_alerts WHERE company='Synthetic'"
        ).fetchone()["n"],
        2,
    )

    owners = [
        r["owner"] for r in db.execute("SELECT owner FROM profiles ORDER BY owner")
    ]
    t.assertEqual(len(owners), 2)
    for owner in owners:
        db.execute(
            "INSERT INTO job_feedback VALUES (%s,'Synthetic','1','saved')", (owner,)
        )
    db.execute(
        "INSERT INTO alert_preferences VALUES (%s,1,0) ON CONFLICT(owner) DO UPDATE SET deadlines=0",
        (owners[1],),
    )
    due = datetime.fromtimestamp(clock, timezone.utc).date() + timedelta(days=2)

    def closing(company):
        return {
            "1": Posting(
                "Engineer",
                "India",
                "https://example.org/role",
                f"Python. Apply by {due}",
                {},
            )
        }

    for hours in (7, 14):
        t.assertTrue(tick(db, {"Synthetic"}, lambda: clock + hours * 3600, closing)[0])
    reminders = db.execute(
        "SELECT owner FROM career_alerts WHERE company='Synthetic' AND kind='deadline'"
    ).fetchall()
    t.assertEqual([r["owner"] for r in reminders], owners[:1])

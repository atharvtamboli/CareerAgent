import tracemalloc
from career import Posting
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

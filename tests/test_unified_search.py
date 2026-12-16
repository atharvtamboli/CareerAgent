import unittest
from datetime import datetime, timezone
from core.discovery_search import search


class Filters(unittest.TestCase):
    def test_combined(self):
        row = dict(
            title="Machine Learning Internship",
            location="Mumbai, India",
            company="Test",
            id="123",
            url="https://example.org/jobs/123",
            employment_type="full time",
            remote=True,
            posted_at=datetime.now(timezone.utc).isoformat(),
        )
        self.assertEqual(
            len(
                search(
                    [row], "ML intern", "india", 7, "full-time", "remote", "internship"
                )
            ),
            1,
        )
        for key, value in (
            ("employment_type", None),
            ("location", "London"),
            ("posted_at", None),
            ("remote", False),
        ):
            self.assertFalse(
                search(
                    [{**row, key: value}],
                    "ML intern",
                    "India",
                    7,
                    "full time",
                    "remote",
                )
            )
        self.assertFalse(search([row], "NLP"))
        self.assertEqual(len(search([row, dict(row, id="copy")], "ML")), 1)

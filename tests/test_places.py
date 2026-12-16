import unittest
from core.locations import places
from core.discovery_search import search


class Places(unittest.TestCase):
    def test_source_only(self):
        self.assertEqual(places("Bangalore, Karnataka, India"), ("Bengaluru", "India"))
        self.assertEqual(places("Gurgaon"), ("Gurugram", None))
        self.assertEqual(places("Pune or Chennai, India"), (None, "India"))
        self.assertEqual(places("Indianapolis, IN"), (None, None))
        self.assertEqual(places("Remote"), (None, None))

    def test_country(self):
        row = dict(
            company="Example",
            title="Engineer",
            location="Bangalore, India",
            city="Bengaluru",
            country="India",
            url="https://example.org/jobs/123",
        )
        self.assertEqual(len(search([row], "", "Bengaluru")), 1)
        self.assertEqual(
            len(
                search(
                    [dict(row, location="Indianapolis", city=None, country=None)],
                    "",
                    "India",
                )
            ),
            0,
        )

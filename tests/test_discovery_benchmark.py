"""Synthetic labelled query regression test. Indices are zero-based title labels."""

import json
from pathlib import Path
import unittest
from core.discovery_search import search


class LabelledQueryRegression(unittest.TestCase):
    def test_expected_results(self):
        labels = json.loads(
            Path(__file__).with_name("discovery_benchmark.json").read_text()
        )
        rows = [
            dict(
                id=n,
                title=title,
                company="Fixture",
                location="Pune, India" if n % 2 == 0 else "Bengaluru, India (Remote)",
                url=f"https://example.org/jobs/{n}",
            )
            for n, title in enumerate(labels["titles"])
        ]
        self.assertGreaterEqual(len(labels["queries"]), 30)
        tp = fp = fn = 0
        for query, expected in labels["queries"].items():
            ids = {r["id"] for r in search(rows, query)}
            tp += len(ids.intersection(expected))
            fp += len(ids.difference(expected))
            fn += len(set(expected) - ids)
            with self.subTest(query=query):
                self.assertEqual(ids, set(expected))
        print("queries", len(labels["queries"]), "TP", tp, "FP", fp, "FN", fn)

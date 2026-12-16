import unittest, json
from pathlib import Path
from core.cluster import cluster


class Labels(unittest.TestCase):
    def test_pairs(self):
        pairs = json.loads(Path(__file__).with_name("pairs.json").read_text())
        tp = fp = 0
        self.assertGreaterEqual(len(pairs), 40)
        for label, a, b in pairs:
            results = cluster([a, b])
            if len(results) == 1:
                tp += int(label)
                fp += int(not label)
                self.assertIn(a["url"], results[0]["links"])
                self.assertIn(b["url"], results[0]["links"])
        self.assertGreaterEqual(tp, 15)
        self.assertGreaterEqual(tp / (tp + fp), 0.98)
        print("TP", tp, "FP", fp)

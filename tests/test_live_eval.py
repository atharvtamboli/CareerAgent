import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ops import live_eval as ev
from ops.link_integrity import classify


class LabelHandling(unittest.TestCase):
    def test_ignore_missing_and_nonmerged(self):
        with TemporaryDirectory() as td, patch.object(ev, "ROOT", Path(td)):
            ev.write(
                "dedup_review.csv",
                ["decision", ev.DUP],
                [["merged", "y"], ["merged", ""], ["candidate", "n"], ["near", "n"]],
            )
            ev.write(
                "relevance_review.csv",
                ["query", ev.LABEL],
                [["a", "y"]] * 10 + [["a", "n"]] * 10 + [["b", ""]] * 20,
            )
            out = io.StringIO()
            with redirect_stdout(out):
                ev.score()
            self.assertIn("precision 1.0 1", out.getvalue())
            self.assertIn("Precision@20 0.5 complete queries 1", out.getvalue())
            with self.assertRaises(ValueError):
                ev.write("dedup_review.csv", [], [])

    def test_status(self):
        self.assertEqual(
            [classify(n) for n in (200, 301, 404, 410, 401, 403, 429, 503)],
            ["alive", "redirected", "dead", "dead"] + ["inconclusive"] * 4,
        )

import os
import secrets
import unittest
from unittest.mock import patch
from pathlib import Path
from fastapi.testclient import TestClient
from api.main import create_api


class Policy(unittest.TestCase):
    @patch.dict(os.environ, CAREER_ENV="production", CAREER_SESSION_SECRET="a" * 64)
    def test_secret(self):
        with self.assertRaises(RuntimeError):
            create_api(Path("unused"))
        with patch.dict(
            os.environ, CAREER_SESSION_SECRET=secrets.token_hex(32), DATABASE_URL=""
        ):
            with self.assertRaises(RuntimeError):
                create_api(Path("unused"))

    def test_policy(self):
        with TestClient(create_api(Path("missing"))) as c:
            with self.assertLogs("career", level="INFO") as logs:
                r = c.get("/healthz?q=private@example.org")
            self.assertNotIn("private", str(logs.output))
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.headers["x-frame-options"], "DENY")
            self.assertEqual(len(r.headers["x-request-id"]), 32)
            self.assertEqual(c.post("/healthz").status_code, 403)
            self.assertNotIn(
                "access-control-allow-origin",
                c.get("/healthz", headers={"Origin": "https://outside.test"}).headers,
            )

    def test_failure(self):
        app = create_api(Path("missing"))

        @app.get("/failure")
        def fail():
            raise ValueError("private@example.test")

        with TestClient(app) as c, patch("api.security.report_failure") as monitor:
            result = c.get("/failure")
            self.assertEqual(result.status_code, 500)
            self.assertNotIn("private", result.text)
            monitor.assert_called_once_with(result.headers["x-request-id"])

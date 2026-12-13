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
            self.assertIn("camera=()", r.headers["permissions-policy"])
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
            monitor.assert_called_once()
            self.assertEqual(monitor.call_args.args[0], result.headers["x-request-id"])
            self.assertIsInstance(monitor.call_args.args[1], ValueError)


    def test_body_limit(self):
        from api.security import BODY_LIMIT

        headers = {"X-Career-Request": "1"}
        with TestClient(create_api(Path("missing"))) as c:
            declared = c.post(
                "/api/v1/auth/login", headers=headers, content=b"x" * (BODY_LIMIT + 1)
            )
            self.assertEqual(declared.status_code, 413)
            self.assertEqual(len(declared.headers["x-request-id"]), 32)
            chunked = c.post(
                "/api/v1/auth/login",
                headers=headers,
                content=(b"x" * 65536 for _ in range(BODY_LIMIT // 65536 + 2)),
            )
            self.assertEqual(chunked.status_code, 413)
            self.assertNotEqual(
                c.post("/api/v1/auth/login", headers=headers, json={}).status_code,
                413,
            )


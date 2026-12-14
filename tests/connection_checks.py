import base64
import os
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from pilot.gmail_integration import SCOPE


def exercise(t, c):
    root = "/api/v1/connections/"

    def begin(kind):
        response = c.post(root + kind + "/start", json={"consent": True})
        t.assertEqual(response.status_code, 200, response.text)
        query = parse_qs(urlsplit(response.json()["url"]).query)
        t.assertEqual(query["code_challenge_method"], ["S256"])
        return dict(code="mock", state=query["state"][0])

    env = {}
    for client in ("GOOGLE_LOGIN", "GMAIL"):
        env[client + "_CLIENT_ID"] = "demo"
        env[client + "_CLIENT_SECRET"] = "mock"
        env["CAREER_" + client + "_CALLBACK"] = "https://example.test/callback"
    with patch.dict(os.environ, env), patch("api.connections.fetch") as provider:
        for i in range(2):
            provider.side_effect = [
                {"access_token": "demo"},
                {
                    "email": "bob@example.test",
                    "email_verified": True,
                    "sub": "fixture-id",
                },
            ]
            params = begin("google")
            r = c.get(root + "google/callback", params=params)
            t.assertEqual(r.status_code, 200, r.text)
            t.assertEqual(
                c.get(root + "google/callback", params=params).status_code, 400
            )
            if i == 0:
                c.post("/api/v1/logout")
        t.assertEqual(
            c.post(root + "gmail/start", json={"consent": False}).status_code, 422
        )
        message = base64.urlsafe_b64encode(
            b"Subject: Campus role\r\nContent-Type: text/plain\r\n\r\nOriginal notice"
        ).decode()
        provider.side_effect = [
            {"access_token": "demo", "expires_in": 100, "scope": SCOPE},
            {"messages": [{"id": "m1"}]},
            {"raw": message},
        ]
        t.assertEqual(
            c.get(root + "gmail/callback", params=begin("gmail")).status_code, 200
        )
        t.assertEqual(
            c.post(
                root + "gmail/search", json=dict(query="campus", consent=True)
            ).json(),
            ["m1"],
        )
        selection = dict(
            consent=True,
            message_id="m1",
            company="Sample",
            url="https://example.org/jobs",
        )
        r = c.post(root + "gmail/preview", json=selection)
        t.assertIn("Original notice", r.text)
        t.assertEqual(c.get("/api/v1/me/imports").json(), [])
        t.assertEqual(c.delete(root + "gmail").status_code, 200)
        t.assertEqual(c.post(root + "gmail/preview", json=selection).status_code, 403)

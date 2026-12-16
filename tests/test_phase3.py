import unittest
from unittest.mock import patch
import httpx
from worker.boards import scan


class Names(unittest.TestCase):
    def test_metadata(self):
        def response(url):
            data = (
                {"name": "Official"}
                if "/jobs?" not in url
                else {
                    "meta": {"total": 1},
                    "jobs": [
                        {
                            "title": "Engineer",
                            "id": 1,
                            "absolute_url": "https://example.org/jobs/1",
                        }
                    ],
                }
            )
            return httpx.Response(200, json=data, request=httpx.Request("GET", url))

        with (
            patch("worker.boards.public"),
            patch("worker.boards.get", side_effect=response) as get,
        ):
            _, rows = scan("greenhouse", "example")
            self.assertEqual(
                get.call_args.args[0],
                "https://boards-api.greenhouse.io/v1/boards/example",
            )
            self.assertEqual(rows[0]["company"], "Official")

    def test_missing_not_inferred(self):
        url = "https://jobs.ashbyhq.com/test/1"
        for platform, d in [
            ("ashby", {"jobs": [{"title": "Test", "id": "1", "jobUrl": url}]}),
            (
                "lever",
                [
                    {
                        "text": "Test",
                        "id": "1",
                        "hostedUrl": "https://jobs.lever.co/test/1",
                        "categories": {},
                    }
                ],
            ),
        ]:
            with (
                patch("worker.boards.public"),
                patch(
                    "worker.boards.get",
                    return_value=httpx.Response(
                        200, json=d, request=httpx.Request("GET", url)
                    ),
                ),
            ):
                self.assertIsNone(scan(platform, "test")[1][0]["company"])

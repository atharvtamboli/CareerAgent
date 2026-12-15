import unittest
import httpx

from core.open_discovery import board_candidates, search_candidates, search_searxng


class DiscoveryTests(unittest.TestCase):
    def test_board_registry_only_builds_known_endpoints(self):
        rows = board_candidates({"lever": ["acme", "acme", "../bad"],
                                 "ashby": ["test"], "unknown": ["x"]})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].status, "needs_review")
        self.assertEqual(rows[0].url, "https://api.lever.co/v0/postings/acme?mode=json")

    def test_search_allowlist_and_duplicate(self):
        urls = ["https://jobs.example.com/1#one", "https://jobs.example.com/1#two",
                "https://example.com.evil.test/1", "https://user@example.com/2",
                "http://example.com/3", "https://example.com:999/4"]
        rows = search_candidates({"results": [{"url": url, "title": "AI Intern"} for url in urls]},
                                 ["example.com"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].url, "https://jobs.example.com/1")
        self.assertEqual(rows[0].status, "needs_review")

    def test_search_client(self):
        def respond(request):
            self.assertEqual(request.url.path, "/search")
            self.assertEqual(request.url.params["format"], "json")
            self.assertEqual(request.url.params["q"], "AI Intern")
            return httpx.Response(200, json={"results": [{"url": "https://example.com/job", "title": "AI Intern"}]})
        rows = search_searxng("http://localhost:8080", "AI Intern", ["example.com"],
                              transport=httpx.MockTransport(respond))
        self.assertEqual(len(rows), 1)

    def test_no_domains(self):
        with self.assertRaises(ValueError):
            search_candidates({"results": []}, [])

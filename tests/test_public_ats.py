from unittest import TestCase
import httpx
from worker.public_ats import scan_public


class PublicBoards(TestCase):
    def scan(self, platform, *pages):
        it = iter(pages)

        def get(url):
            return httpx.Response(200, json=next(it), request=httpx.Request("GET", url))

        return scan_public(platform, "Example", get, lambda url: None)[1]

    def test_account(self):
        j = dict(
            shortcode="abc",
            title="Intern",
            url="https://apply.workable.com/j/abc",
            city="Pune",
            country="India",
        )
        self.assertEqual(
            self.scan("workable", dict(name="Example", jobs=[j]))[0]["location"],
            "Pune, India",
        )
        with self.assertRaises(ValueError):
            self.scan("workable", dict(jobs=[], total=1))

    def test_paginated(self):
        def page(offset, key):
            return dict(
                offset=offset,
                totalFound=2,
                content=[
                    dict(
                        id=key,
                        name="Analyst",
                        company=dict(identifier="Example", name="Example"),
                    )
                ],
            )

        self.assertEqual(len(self.scan("smartrecruiters", page(0, 10), page(1, 11))), 2)
        for last in [
            page(0, 11),
            page(1, 10),
            dict(offset=1, totalFound=2, content=[]),
        ]:
            with self.assertRaises(ValueError):
                self.scan("smartrecruiters", page(0, 10), last)

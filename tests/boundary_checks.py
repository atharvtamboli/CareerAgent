import tempfile
import unittest
from pathlib import Path

from core.matching import eligibility, needs_academic_review, rank_jobs
from pilot.profile_app import create_app


class Boundaries(unittest.TestCase):
    def test_private_erasure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            app = create_app(path / "profile.sqlite", jobs_database=path / "catalogue.sqlite")
            client = app.test_client()
            client.get("/account")

            def post(route, **body):
                with client.session_transaction() as s:
                    body["csrf"] = s["csrf"]
                return client.post(route, data=body)

            password = "A synthetic passphrase"
            self.assertEqual(post("/account", action="register", email="fixture@example.test", password=password).status_code, 302)
            client.get("/privacy")
            with client.session_transaction() as s:
                cookie = dict(s)
            self.assertEqual(post("/privacy", action="delete", password="wrong", confirm="DELETE").status_code, 403)
            self.assertEqual(post("/privacy", action="delete", password=password).status_code, 400)
            self.assertEqual(post("/privacy", action="delete", password=password, confirm="DELETE").status_code, 302)
            with client.session_transaction() as s:
                s.update(cookie)
            self.assertEqual(client.get("/api/v1/me/matches").status_code, 401)

    def test_academic_requirements(self):
        for description, fields in [
            ("Final year students only", {"study_year":"graduated"}),
            ("Third year students", {"study_year":"2"}),
            ("Only penultimate year students", {"study_year":"final"}),
            ("IITs only", {"college":"Other University"}),
            ("Graduates only", {"study_year":"3"}),
            ("No active backlogs", {"backlogs":"2"}),
            ("CGPA of at least 8/10", {"cgpa":"7.5"}),
            ("Degree in Computer Science only", {"branch":"Mechanical"}),
            ("Degree completed in 2025 is mandatory", {"study_year":"graduated","year":"2026"}),
            ("3 years of experience", {"experience_years":"1"}),
        ]:
            with self.subTest(description=description):
                job = dict(title="Engineer", description=description)
                self.assertTrue(eligibility(job, fields)[0])
                self.assertTrue(needs_academic_review(eligibility(job, {})[1]))
        for text in ("Must be a citizen of India", "Must be authorized to work in India", "Degree in Statistics", "Tier 1 colleges only"):
            self.assertTrue(needs_academic_review(eligibility(dict(title="Engineer", description=text), {})[1]), text)
        for text in ("Final year project", "Fourth year of operations", "Third year students", "Year 3 students", "Final year graduating in 2028", "At least third year students"):
            self.assertFalse(eligibility(dict(title="Engineer", description=text), dict(study_year="3", year="2028"))[0])
        self.assertTrue(needs_academic_review(eligibility(dict(title="New graduate", description=""), {})[1]))

    def test_search_and_duplicates(self):
        jobs = [dict(company="A",id=str(i),title="Civil Engineer",description="Site",location="India",url="https://example.test/1?utm_source="+str(i)) for i in range(2)]
        self.assertEqual(len(rank_jobs(jobs, {}, "civil", False)), 1)
        self.assertEqual(rank_jobs(jobs, {}, "unknown", False), [])
        self.assertEqual(rank_jobs(jobs, dict(roles="Software Engineer Intern"), "", True, use_semantics=False), [])

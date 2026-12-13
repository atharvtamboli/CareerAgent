import unittest
from core.matching import rank_jobs, canonical


def dataset():
    for i in range(24):
        year = 2027 + i % 4
        branch = ["Computer Science", "Mechanical Engineering"][i % 2]
        loc = ["Pune", "Chennai", "Delhi"][i % 3]
        fields = dict(
            roles="Software Engineer",
            skills="Python",
            locations=loc,
            branch=branch,
            year=str(year),
            experience_years=str(i % 3),
        )
        other = (
            "Mechanical Engineering"
            if branch == "Computer Science"
            else "Computer Science"
        )
        examples = [
            ("recommended", f"Applicants must be graduating in {year}.", loc),
            ("recommended", "Python programming", loc),
            ("recommended", f"Only {branch} students.", loc),
            ("recommended", f"Minimum of {i % 3} years of experience.", loc),
            ("excluded", f"Applicants must be graduating in {year + 1}.", loc),
            ("excluded", f"Only {other} students.", loc),
            ("excluded", "Requires 5 years of professional experience.", loc),
            ("excluded", "Python", "London"),
            ("excluded", f"Class of {year - 2} only.", loc),
            (
                "review",
                "Only Electrical Engineering or Computer Science students.",
                loc,
            ),
        ]
        yield (
            fields,
            [
                (
                    label,
                    dict(
                        title="Software Engineer",
                        description=text,
                        location=place,
                        company="Fixture",
                        id=str(n),
                        url=f"https://example.org/{n}",
                    ),
                )
                for n, (label, text, place) in enumerate(examples)
            ],
        )


def measure():
    count = correct = conflicts = bad = matches = hits = 0
    for fields, pairs in dataset():
        jobs = [j for _, j in pairs]
        predicted = {}
        for category in ("recommended", "excluded", "review"):
            ranked = rank_jobs(
                jobs, fields, "", True, bucket=category, use_semantics=False
            )
            for j, _, _ in ranked:
                predicted[j["id"]] = category
            if category == "recommended":
                hits += sum(
                    pairs[int(j["id"])][0] == "recommended" for j, _, _ in ranked[:3]
                )
                matches += 3
        for expected, j in pairs:
            got = predicted.get(j["id"])
            count += 1
            correct += got == expected
            conflicts += expected == "excluded"
            bad += expected == "excluded" and got == "recommended"
    return dict(
        pairs=count,
        correct=correct,
        precision_at_3=hits / matches,
        bucket_accuracy=correct / count,
        conflicts=conflicts,
        false_recommendations=bad,
        false_rate=bad / conflicts,
    )


class Ranking(unittest.TestCase):
    def test_evaluation(self):
        result = measure()
        print(result)
        self.assertEqual(result["false_rate"], 0)
        self.assertGreaterEqual(result["bucket_accuracy"], 0.95)
        self.assertGreaterEqual(result["precision_at_3"], 0.95)
        self.assertEqual(
            canonical("https://EXAMPLE.org/jobs/1/?utm_source=ad"),
            canonical("https://example.org/jobs/1"),
        )
        self.assertNotEqual(
            canonical("https://example.org/?id=1"),
            canonical("https://example.org/?id=2"),
        )

import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def exercise(t, c):
    c.headers.update({"X-Career-Request": "1"})
    password = secrets.token_urlsafe(20)

    def register(name):
        r = c.post(
            "/api/v1/auth/register",
            json=dict(email=name + "@example.test", password=password),
        )
        t.assertEqual(r.status_code, 200, r.text)
        return c.cookies["career"]

    p = "/api/v1/me/"
    role = dict(company="A", job_id="2")
    t.assertEqual(c.get(p + "profile").status_code, 401)
    token = register("alice")
    for query, total in [
        ({"employer": "A"}, 1),
        ({"employer": "B"}, 0),
        ({"workplace": "remote"}, 0),
        ({"role": "internship"}, 0),
    ]:
        t.assertEqual(
            len(c.get("/api/v1/openings", params=query).json()["items"]), total
        )
    prefs = dict(matches=False, deadlines=True)
    t.assertEqual(c.put(p + "preferences", json=prefs).json(), prefs)
    t.assertEqual(c.get(p + "preferences").json(), prefs)
    t.assertEqual(
        c.get(p + "job", params={"company": "A", "jid": "2"}).status_code, 200
    )
    t.assertEqual(
        c.post(
            p + "resume",
            files={"file": ("cv.txt", b"Skills\nPython")},
            data={"consent": "false"},
        ).status_code,
        403,
    )
    r = c.post(
        p + "resume",
        files={"file": ("cv.txt", b"Skills\nPython")},
        data={"consent": "true"},
    )
    t.assertEqual(r.status_code, 200, r.text)
    t.assertFalse(c.get(p + "matches").json()["confirmed"])
    from extraction_checks import fixture

    raw = fixture(20)[1]
    pdf = c.post(
        "/api/v1/resumes/review",
        headers={"X-Resume-Consent": "1"},
        files={"file": ("cv.pdf", raw, "application/pdf")},
    )
    t.assertEqual(pdf.status_code, 200, pdf.text)
    t.assertIn("Python", pdf.json()["fields"]["skills"])
    t.assertEqual(
        c.put(
            p + "watch", json={"role": "Engineer", "auto": True, "days": "all"}
        ).status_code,
        200,
    )
    t.assertEqual(
        c.put(
            p + "progress", json={"done": ["one"], "answers": {"Git": "known"}}
        ).status_code,
        200,
    )
    secret = "Alice-private"
    t.assertEqual(
        c.put(
            p + "profile",
            json=dict(
                fields=dict(name=secret, skills="Go", roles="Engineer"), confirm=True
            ),
        ).status_code,
        200,
    )
    t.assertTrue(c.get(p + "matches").json()["confirmed"])
    t.assertEqual(
        c.put(
            p + "roles", json=dict(**role, state="saved", reminder="2027-01-03")
        ).status_code,
        200,
    )
    from worker.runner import tick
    from pilot.career import Posting

    c.put(p + "preferences", json=dict(matches=True, deadlines=True))
    with c.app.state.pool.connection() as db:
        tick(
            db,
            {"JourneyTest"},
            pull=lambda company: {
                "101": Posting(
                    "Software Engineer",
                    "India",
                    "https://example.org/test",
                    "Go software engineer",
                    {},
                )
            },
        )
    t.assertTrue(any(a["company"] == "JourneyTest" for a in c.get(p + "alerts").json()))
    t.assertTrue(any(a["company"] == "JourneyTest" for a in c.get(p + "watch/history").json()))
    gate = Barrier(2, timeout=10)

    def claim_notification():
        gate.wait()
        response = c.post(p + "watch/claim")
        t.assertEqual(response.status_code, 200, response.text)
        return response.json()["count"]

    with ThreadPoolExecutor(max_workers=2) as workers:
        claims = [workers.submit(claim_notification) for _ in range(2)]
        t.assertEqual(sorted(claim.result(timeout=15) for claim in claims), [0, 1])
    t.assertEqual(c.post(p + "watch/claim").json()["count"], 0)
    t.assertIn("20270103", c.get(p + "calendar.ics").text)
    r = c.post(p + "applications", json=role)
    t.assertEqual(r.status_code, 200, r.text)
    kit = p + "applications/" + str(r.json()["id"])
    payload = dict(resume=secret, cover="test", answers="draft", reviewed=True)
    version = c.put(kit, json=payload).json()["version"]
    export = kit + "/" + str(version) + "/docx"
    t.assertTrue(c.get(export).content.startswith(b"PK"))
    restore = kit + "/" + str(version) + "/restore"
    restored = c.post(restore).json()["id"]
    t.assertEqual(c.get(kit + "/" + str(restored) + "/docx").status_code, 404)
    t.assertIn(secret, c.get(p + "revisions").text)
    t.assertEqual(
        c.post(
            p + "imports",
            json=dict(
                consent=True,
                kind="paste",
                raw="",
                fields=dict(
                    company="A",
                    title=secret,
                    description="Test",
                    url="https://example.org/jobs",
                ),
            ),
        ).status_code,
        200,
    )
    c.cookies.clear()
    c.cookies.set("career", token)
    t.assertEqual(
        c.post(p + "practice", json=dict(**role, due="2027-03-01")).status_code, 200
    )
    task = c.get(p + "learning-plans").json()[0]["id"]
    journey = c.get(p + "journey")
    t.assertEqual(journey.status_code, 200, journey.text)
    t.assertEqual(journey.json()["progress"]["done"], ["one"])
    t.assertIn('["A","2"]', journey.json()["saved"])
    c.cookies.clear()
    t.assertEqual(c.get(p + "journey").status_code, 401)
    bob = register("bob")
    t.assertEqual(c.get(p + "watch").json(), {})
    t.assertEqual(c.get(p + "watch/history").json(), [])
    t.assertEqual(c.post(p + "watch/claim").json(), {"count": 0})
    t.assertTrue(c.get(p + "preferences").json()["matches"])
    t.assertEqual(c.delete(p + "imports").status_code, 200)
    t.assertEqual(c.get("/api/v1/billing/orders").json(), [])
    t.assertEqual(c.put(p + f"tasks/{task}?completed=true").status_code, 404)
    t.assertEqual(c.get(p + "imports").json(), [])
    t.assertEqual(c.get(p + "learning-plans").json(), [])
    for endpoint in [
        "profile",
        "roles",
        "applications",
        "matches",
        "calendar",
        "calendar.ics",
        "jobs/A/2",
    ]:
        r = c.get(p + endpoint + "?owner=1")
        t.assertEqual(r.status_code, 200, r.text)
        t.assertNotIn(secret, r.text)
    t.assertEqual(c.get(kit).status_code, 404)
    t.assertEqual(c.post(restore).status_code, 404)
    t.assertEqual(c.get(p + "revisions").json(), [])
    t.assertEqual(c.get(p + "alerts").json(), [])
    t.assertEqual(c.post(p + "alerts/read").json()["marked"], 0)
    t.assertEqual(
        c.post("/api/v1/sources/refresh", json={"company": "Acorn"}).status_code, 403
    )
    t.assertEqual(c.put(kit, json=payload).status_code, 404)
    t.assertEqual(c.get(export).status_code, 404)
    t.assertEqual(c.get("/api/v1/sources").status_code, 403)
    t.assertNotIn(
        secret, c.post(p + "privacy/export", json=dict(password=password)).text
    )
    c.cookies.clear()
    c.cookies.set("career", token)
    t.assertIn(secret, c.post(p + "privacy/export", json=dict(password=password)).text)
    t.assertEqual(
        c.post(
            p + "privacy/delete", json=dict(password="bad", confirmation="DELETE")
        ).status_code,
        403,
    )
    t.assertEqual(
        c.post(
            p + "privacy/delete", json=dict(password=password, confirmation="DELETE")
        ).status_code,
        200,
    )
    c.cookies.clear()
    c.cookies.set("career", token)
    t.assertEqual(c.get(p + "profile").status_code, 401)
    c.cookies.clear()
    c.cookies.set("career", bob)
    t.assertEqual(c.get(p + "profile").status_code, 200)
    from payment_checks import check

    check(t, c)

    t.assertEqual(c.post("/api/v1/logout").status_code, 200)
    c.cookies.clear()
    c.cookies.set("career", bob)
    t.assertEqual(c.get(p + "profile").status_code, 401)
    c.cookies.clear()
    creds = dict(email="bob@example.test", password=password)
    t.assertEqual(
        c.post(
            "/api/v1/auth/login", json=dict(creds, password=password + "bad")
        ).status_code,
        401,
    )
    t.assertEqual(c.post("/api/v1/auth/login", json=creds).status_code, 200)
    t.assertEqual(c.get(p + "profile").status_code, 200)
    t.assertEqual(c.post("/api/v1/auth/register", json=creds).status_code, 409)

    from connection_checks import exercise as connection_checks

    connection_checks(t, c)
    throttle_isolation(t, c, password)


def throttle_isolation(t, c, password):
    """Limits are per account or e-mail: one caller cannot lock everyone out.

    Every request here arrives from one client address, as it would through the
    Next.js proxy, so the address bucket must stay a loose ceiling.
    """
    p = "/api/v1/me/"
    bob = c.cookies["career"]
    c.cookies.clear()
    r = c.post(
        "/api/v1/auth/register",
        json=dict(email="carol@example.test", password=password),
    )
    t.assertEqual(r.status_code, 200, r.text)
    carol = c.cookies["career"]
    c.cookies.clear()
    c.cookies.set("career", bob)
    codes = [
        c.post(p + "privacy/export", json=dict(password=password)).status_code
        for _ in range(18)
    ]
    t.assertIn(429, codes)
    t.assertGreaterEqual(codes.index(429), 10)
    c.cookies.clear()
    c.cookies.set("career", carol)
    t.assertEqual(
        c.post(p + "privacy/export", json=dict(password=password)).status_code, 200
    )
    c.cookies.clear()
    bad = dict(email="mallory@example.test", password=password)
    codes = [c.post("/api/v1/auth/login", json=bad).status_code for _ in range(18)]
    t.assertIn(429, codes)
    t.assertGreaterEqual(codes.index(429), 10)
    good = dict(email="carol@example.test", password=password)
    t.assertEqual(c.post("/api/v1/auth/login", json=good).status_code, 200)
    c.cookies.clear()
    c.cookies.set("career", bob)

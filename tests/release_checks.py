import io,os,shutil
from pilot.pilot_backup import copy_stores
from pilot.phase4 import run_cycle
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import create_api
from pilot.profile_app import create_app, extract
from datetime import datetime, timedelta, timezone
from pilot.release_limits import reserve_search
from core.resume_profile import repair_spacing


class ReleaseTests(unittest.TestCase):
    def test_numeric_study_year_matches_mixed_minimum_rule(self):
        from core.matching import eligibility, needs_academic_review

        student = {"year": "2028", "study_year": "4"}
        job = {"title": "Intern", "description": "Final year or third year onwards"}
        conflicts, notes = eligibility(job, student)
        self.assertFalse(conflicts)
        self.assertFalse(needs_academic_review(notes))
        self.assertTrue(any(note.startswith("Matches employer criterion:") for note in notes))
        job["description"] = "Fourth year completed"
        self.assertTrue(eligibility(job, student)[0])
        job["description"] = "Only 2027 graduates"
        self.assertTrue(eligibility(job, student)[0])

    def test_remembered_gmail_connection_survives_restart_and_revokes(self):
        from cryptography.fernet import Fernet
        from pilot.gmail_integration import SCOPE
        from urllib.parse import parse_qs, urlsplit

        config = {"GMAIL_CLIENT_ID": "test", "GMAIL_CLIENT_SECRET": "test",
                  "CAREER_GMAIL_TOKEN_KEY": Fernet.generate_key().decode()}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, config):
            root = Path(folder)
            private, jobs = root / "private.sqlite", root / "jobs.sqlite"
            client = create_app(private, "test", jobs).test_client()
            password = "a-strong-test-password"
            client.get("/account")

            def post(client, path, **form):
                with client.session_transaction() as state:
                    form["csrf"] = state["csrf"]
                return client.post(path, data=form)

            self.assertEqual(post(client, "/account", action="register",
                                  email="gmail@example.test", password=password).status_code, 302)
            client.get("/integrations")
            self.assertEqual(post(client, "/integrations", action="consent").status_code, 302)
            auth = post(client, "/gmail", action="connect", remember="yes")
            query = parse_qs(urlsplit(auth.location).query)
            self.assertEqual(query["access_type"], ["offline"])
            with patch("pilot.gmail_integration.fetch", return_value={"scope": SCOPE, "refresh_token": "synthetic-secret"}):
                self.assertEqual(client.get("/gmail/callback", query_string={
                    "state": query["state"][0], "code": "synthetic-code",
                }).status_code, 302)
            with closing(sqlite3.connect(private)) as db:
                self.assertNotIn(b"synthetic-secret", db.execute(
                    "SELECT sealed_refresh FROM gmail_connections").fetchone()[0])
            self.assertEqual(post(client, "/logout").status_code, 302)
            client = create_app(private, "test", jobs).test_client()
            client.get("/account")
            self.assertEqual(post(client, "/account", action="login",
                                  email="gmail@example.test", password=password).status_code, 302)
            with patch("pilot.gmail_integration.fetch", side_effect=[{"access_token": "access"}, {"messages": []}]) as fetch:
                self.assertIn(b"Search Gmail", client.get("/gmail").data)
                fetch.assert_not_called()
                self.assertEqual(post(client, "/gmail", action="search", query="internship").status_code, 200)
                self.assertEqual(fetch.call_args_list[0].args[1]["refresh_token"], "synthetic-secret")
                self.assertEqual(fetch.call_args_list[1].kwargs["token"], "access")
            self.assertEqual(post(client, "/integrations", action="revoke").status_code, 302)
            self.assertEqual(client.get("/gmail").status_code, 403)
            with closing(sqlite3.connect(private)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM gmail_connections").fetchone()[0], 0)

    def test_expired_import_preview_cannot_be_confirmed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private = root / "private.sqlite"
            client = create_app(private, "test", root / "jobs.sqlite").test_client()
            client.get("/account")
            with client.session_transaction() as state:
                state["owner"] = 1
                csrf = state["csrf"]
            with closing(sqlite3.connect(private)) as db, db:
                db.execute("INSERT INTO import_consent VALUES(1)")
                db.execute("INSERT INTO import_preview VALUES(1,'manual','[{}]',0)")
            self.assertEqual(client.post("/integrations", data={
                "csrf": csrf, "action": "confirm_preview",
            }).status_code, 303)
            with closing(sqlite3.connect(private)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM private_opportunities").fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT count(*) FROM import_preview").fetchone()[0], 0)

    def test_expired_worker_cannot_publish_after_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private, jobs = root / "private.sqlite", root / "jobs.sqlite"
            start = datetime(2026, 12, 9, tzinfo=timezone.utc)
            replacement = start + timedelta(hours=2)
            clock = iter((start, replacement)).__next__

            def replace_worker(_path):
                self.assertTrue(run_cycle(private, jobs, pull=lambda _path: True,
                                          clock=lambda: replacement))
                return False

            with patch("pilot.phase4.snapshot", return_value=([], set())), patch("pilot.phase4.build_alerts") as alerts:
                self.assertFalse(run_cycle(private, jobs, pull=replace_worker, clock=clock))
                alerts.assert_called_once()
            with closing(sqlite3.connect(private)) as db:
                self.assertEqual(db.execute("SELECT started,message FROM worker_status").fetchone(),
                                 (replacement.isoformat(), "Completed with employer feed failures"))

    def test_backup_and_recovery_preserve_committed_wal_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, backup, recovery = (root / name for name in ("source", "backup", "recovery"))
            source.mkdir()
            with closing(sqlite3.connect(source / "profiles.sqlite")) as db:
                db.execute("PRAGMA journal_mode=WAL")
                with db:
                    db.execute("CREATE TABLE profiles (owner INTEGER PRIMARY KEY, label TEXT)")
                    db.execute("INSERT INTO profiles VALUES (7, 'synthetic')")
                copy_stores(source, backup)
            copy_stores(backup, recovery)
            with closing(sqlite3.connect(recovery / "profiles.sqlite")) as db:
                self.assertEqual(db.execute("SELECT * FROM profiles").fetchall(), [(7, "synthetic")])
            with self.assertRaises(FileExistsError):
                copy_stores(source, backup)

    def test_catalogue_cursor_and_external_links(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "jobs.sqlite"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE jobs(company,id,title,location,url,active,description,seen)")
            db.executemany("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)", [
                ("A","1","Developer","India","javascript:invalid",1,"Requirements","2026-12-09"),
                ("A","2","Developer","India","https://example.org",1,"Details",None),
                ("A","3","Closed","India","https://example.org/closed",0,"Expired",None)])
            db.commit()
            db.close()
            client = TestClient(create_api(path))
            self.assertEqual(client.get("/api/v1/health/ready").status_code,200)
            page = client.get("/api/v1/openings?limit=1").json()
            self.assertIsNone(page["items"][0]["employer_url"])
            cursor = page["next_cursor"]
            self.assertEqual(client.get("/api/v1/openings",params={"cursor":cursor}).json()["items"][0]["id"],"2")
            self.assertEqual(client.get("/api/v1/openings",params={"cursor":cursor,"q":"x"}).status_code,422)
            detail = client.get("/api/v1/openings/detail", params={"company":"A","job_id":"1"})
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(detail.json()["description"], "Requirements")
            self.assertEqual(detail.json()["last_seen"], "2026-12-09")
            self.assertIsNone(detail.json()["employer_url"])
            self.assertEqual(client.get("/api/v1/openings/detail", params={"company":"A","job_id":"3"}).status_code, 404)

    @unittest.skipUnless(os.environ.get("CAREER_TEST_OCR"), "Enable for an installed OCR engine")
    def test_scanned_resume_through_upload(self):
        from PIL import Image, ImageDraw, ImageFont

        self.assertTrue(os.environ.get("CAREER_TESSERACT") or shutil.which("tesseract"))
        image = Image.new("RGB", (850, 1100), "white")
        draw = ImageDraw.Draw(image)
        draw.multiline_text(
            (70, 90), "Alex Student\nEducation\nExample University\nGraduation year: 2028",
            font=ImageFont.load_default(size=32), fill="black", spacing=16,
        )
        with io.BytesIO() as buffer:
            image.save(buffer, "PDF", resolution=100)
            data = buffer.getvalue()
        self.assertIn("2028", extract("scan.pdf", data))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            client = create_app(root / "private", "test", root / "public").test_client()
            client.get("/account")
            with client.session_transaction() as state:
                csrf = state["csrf"]
            response = client.post("/account", data={"csrf": csrf, "action": "register",
                                  "email": "ocr@example.test", "password": "a-strong-test-password"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(client.get("/profile").status_code, 200)
            with client.session_transaction() as state:
                csrf = state["csrf"]
            response = client.post("/profile", data={"csrf": csrf, "action": "upload",
                                  "cv": (io.BytesIO(data), "scan.pdf")})
            self.assertEqual(response.status_code, 302)
            self.assertIn(b"2028", client.get("/profile").data)
    def test_pilot_session_expires_server_side(self):
        import time
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            client = create_app(root / "private", "test", root / "public").test_client()
            client.get("/account")
            with client.session_transaction() as state:
                csrf = state["csrf"]
            response = client.post("/account", data={"csrf": csrf, "action": "register",
                                  "email": "expiry@example.test", "password": "a-strong-test-password"})
            self.assertEqual(response.status_code, 302)
            with client.session_transaction() as state:
                self.assertAlmostEqual(state["issued"], time.time(), delta=60)
            self.assertEqual(client.get("/profile").status_code, 200)
            with client.session_transaction() as state:
                state["issued"] = time.time() - 9 * 3600
            self.assertEqual(client.get("/profile").status_code, 302)
            with client.session_transaction() as state:
                self.assertNotIn("owner", state)

    def test_pilot_throttle_is_per_account_when_signed_in(self):
        from pilot.release_limits import reserve_login
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        # Signed-in accounts behind one proxy address: 75 attempts exceed the 60
        # address ceiling, but only the per-account bucket (15) is consulted.
        for owner in range(1, 6):
            for _ in range(15):
                self.assertTrue(reserve_login(db, None, f"/coach:{owner}", "secret"))
        self.assertFalse(reserve_login(db, None, "/coach:1", "secret"))
        self.assertTrue(reserve_login(db, None, "/coach:6", "secret"))
        # Anonymous callers still share the address ceiling.
        for _ in range(15):
            self.assertTrue(reserve_login(db, "10.0.0.9", "mallory@example.test", "secret"))
        self.assertFalse(reserve_login(db, "10.0.0.9", "mallory@example.test", "secret"))
        self.assertTrue(reserve_login(db, "10.0.0.9", "other@example.test", "secret"))

    def test_search_budget(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for owner in range(5):
            self.assertTrue(all(reserve_search(db, owner) for _ in range(4)))
            self.assertFalse(reserve_search(db, owner))
        self.assertFalse(reserve_search(db, 6))

    def test_public_sources_and_discovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            client = create_app(root/"private", "test",root/"public").test_client()
            with patch.dict("os.environ",TAVILY_API_KEY="test"), patch("pilot.web_discovery.discover") as search:
                self.assertEqual(client.get("/discover?q=role").status_code,200)
                search.assert_not_called()
            self.assertIn(b"Where opportunities come from",client.get("/sources").data)
            with client.session_transaction() as session:
                session["owner"]=123
                csrf=session["csrf"]
            self.assertEqual(client.post("/openings/refresh",data={"csrf":csrf}).status_code,403)

    def test_mixed_resume(self):
        self.assertEqual(repair_spacing("P y t h o n ,  G o\nSoftware Developer"),"Python, Go\nSoftware Developer")
    def test_google_callback_and_private_export(self):
        import io
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {
            "GOOGLE_LOGIN_CLIENT_ID":"unit","GOOGLE_LOGIN_CLIENT_SECRET":"unit",
            "GOOGLE_LOGIN_CALLBACK":"http://localhost/auth/google/callback"}):
            root=Path(folder)
            client=create_app(root/"private","test",root/"public").test_client()
            client.get("/sources")
            with client.session_transaction() as state:
                csrf=state["csrf"]
            self.assertEqual(client.post("/auth/google",data={"csrf":csrf}).status_code,302)
            with client.session_transaction() as state:
                nonce=state["login_flow"][0]
            responses=[]
            for payload in [b'{"access_token":"test"}',b'{"sub":"123","email":"a@example.test","email_verified":true}']:
                response=MagicMock()
                response.__enter__.return_value=io.BytesIO(payload)
                responses.append(response)
            with patch("pilot.google_login.urlopen",side_effect=responses):
                self.assertEqual(client.get("/auth/google/callback",query_string={"code":"test","state":nonce}).status_code,302)
            self.assertEqual(client.get("/auth/google/callback?code=test&state=old").status_code,400)
            client.get("/privacy")
            with client.session_transaction() as state:
                csrf=state["csrf"]
            exported=client.post("/privacy",data={"csrf":csrf,"action":"export"})
            self.assertEqual(exported.json["account"]["email"],"a@example.test")
    def test_resume_to_private_matches(self):
        import io
        from datetime import datetime, timezone
        from contextlib import closing
        from pilot.career import initialize, record
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject()
        for key,value in (("/Type","/Font"),("/Subtype","/Type1"),("/BaseFont","/Helvetica")):
            font[NameObject(key)] = NameObject(value)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 50 740 Td (Sample Student) Tj 0 -20 Td (Graduation year: 2028) Tj 0 -20 Td (Skills:) Tj 0 -20 Td (P y t h o n ,  S Q L) Tj ET")
        page[NameObject("/Contents")] = stream
        pdf = io.BytesIO()
        writer.write(pdf)
        pdf.seek(0)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            jobs = root/"jobs.sqlite"
            with closing(sqlite3.connect(jobs)) as db:
                initialize(db)
                record(db,"Fixture employer",{str(y):("Software Engineer Intern","India",
                    f"https://example.org/{y}",f"Python. Applicants must be graduating in {y}.")
                    for y in (2027,2028)},None,datetime.now(timezone.utc).isoformat())
            app = create_app(root/"profiles.sqlite","test",jobs)
            client = app.test_client()
            def post(path,**data):
                with client.session_transaction() as session:
                    data["csrf"]=session["csrf"]
                return client.post(path,data=data,follow_redirects=True)
            self.assertEqual(client.get("/api/v1/me/matches").status_code,401)
            client.get("/account")
            post("/account",action="register",email="student@example.org",password="quality test password")
            uploaded=post("/profile",action="upload",cv=(pdf,"resume.pdf"))
            self.assertIn(b"Python",uploaded.data)
            self.assertFalse(client.get("/api/v1/me/matches").json["confirmed"])
            post("/profile",action="save",name="Sample Student",roles="Software Engineer Intern",use_suggestion=["year","skills"])
            recommended=client.get("/api/v1/me/matches").json
            self.assertTrue(recommended["confirmed"])
            self.assertEqual([j["detail"].split("/")[-1] for j in recommended["items"]],["2028"])
            excluded=client.get("/api/v1/me/matches?mode=excluded").json["items"]
            self.assertEqual([j["detail"].split("/")[-1] for j in excluded],["2027"])
            self.assertTrue(any(r["state"]=="conflict" for r in excluded[0]["requirements"]))
            self.assertEqual(app.test_client().get("/api/v1/me/matches?owner=1").status_code,401)
    def test_employer_graduation_month_boundaries(self):
        from core.matching import eligibility, needs_academic_review
        for criterion, month, expected in [
            ("after June 2028","5","excluded"), ("after June 2028","7","met"),
            ("between May 2028 and August 2028","4","excluded"),
            ("between May 2028 and August 2028","7","met"),
            ("between May 2028 and August 2028","","review"),
            ("in June 2028 or Spring 2028","6","met")]:
            with self.subTest(criterion=criterion,month=month):
                conflicts, notes = eligibility({"title":"Intern","description":"Graduating "+criterion},
                                               {"year":"2028","graduation_month":month})
                actual = "excluded" if conflicts else "review" if needs_academic_review(notes) else "met"
                self.assertEqual(actual,expected)
    def test_missing_catalogue_is_unready_and_never_created(self):
        with tempfile.TemporaryDirectory() as folder:
            missing=Path(folder)/"missing.sqlite"
            client=TestClient(create_api(missing))
            self.assertEqual(client.get("/api/v1/health/live").status_code,200)
            self.assertEqual(client.get("/api/v1/health/ready").status_code,503)
            self.assertEqual(client.get("/api/v1/openings").status_code,503)
            self.assertFalse(missing.exists())
    def test_tracker_and_agenda_are_private_and_paginated(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"private.sqlite"
            app=create_app(path,"test",Path(folder)/"jobs.sqlite")
            client=app.test_client()
            for route in ("applications","calendar"):
                self.assertEqual(client.get("/api/v1/me/"+route).status_code,401)
            db=sqlite3.connect(path)
            try:
                db.executemany("INSERT INTO applications(owner,company,job_id,title) VALUES(?,?,?,?)",
                               [(1,"Public company",str(i),f"Role {i}") for i in range(26)]+[(2,"Other","x","Private role")])
                db.execute("INSERT INTO application_followups(application,due) VALUES(1,'2027-01-01'),(27,'2027-01-02')")
                db.commit()
            finally:
                db.close()
            with client.session_transaction() as state:
                state["owner"]=1
            response=client.get("/api/v1/me/applications?owner=2")
            self.assertIn("no-store",response.headers["Cache-Control"])
            page=response.json
            self.assertEqual(len(page["items"]),25)
            self.assertEqual(page["items"][0]["title"],"Role 25")
            older=client.get("/api/v1/me/applications",query_string={"before":page["next_cursor"]}).json
            self.assertEqual([r["title"] for r in older["items"]],["Role 0"])
            self.assertIsNone(older["next_cursor"])
            self.assertEqual(client.get("/api/v1/me/applications?before=9999999999999999999").status_code,422)
            self.assertEqual([e["title"] for e in client.get("/api/v1/me/calendar?owner=2").json["items"]],
                             ["Application follow-up: Role 0"])
    def test_learning_plan_dashboard(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"private.sqlite"
            client=create_app(path,"test",Path(folder)/"jobs.sqlite").test_client()
            endpoint="/api/v1/me/learning-plans"
            self.assertEqual(client.get(endpoint).status_code,401)
            db=sqlite3.connect(path)
            try:
                db.executemany("INSERT INTO learning_plans(owner,title,company,job_id,hours) VALUES(?,?,?,?,?)",
                               [(1,f"Role {i}","Employer",str(i),4) for i in range(26)] + [(2,"Private","Other","x",3)])
                db.executemany("INSERT INTO learning_tasks(plan,completed,due) VALUES(?,?,?)",
                               [(26,1,"2027-01-01"),(26,0,"2027-01-07"),(26,0,"2027-01-04"),(27,0,"2026-12-08")])
                db.commit()
            finally:
                db.close()
            with client.session_transaction() as session:
                session["owner"]=1
            page=client.get(endpoint+"?owner=2").json
            self.assertEqual(len(page["items"]),25)
            first=page["items"][0]
            self.assertEqual((first["title"],first["completed"],first["total"],first["next_due"]),
                             ("Role 25",1,3,"2027-01-04"))
            last=client.get(endpoint,query_string={"before":page["next_cursor"]}).json
            self.assertEqual([row["title"] for row in last["items"]],["Role 0"])
            self.assertIsNone(last["items"][0]["next_due"])
            self.assertIsNone(last["next_cursor"])
            self.assertEqual(client.get(endpoint+"?before=-1").status_code,422)

    def test_private_reads_ignore_requested_owner(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = create_app(root/"private.sqlite", "test", root/"jobs.sqlite")
            a, b = app.test_client(), app.test_client()
            with closing(sqlite3.connect(root/"private.sqlite")) as db, db:
                db.executemany("INSERT INTO applications(owner,company,job_id,title) VALUES(?,?,?,?)",
                               [(1,"Employer","a","Alice private"),(2,"Employer","b","Bob private")])
            for client, owner, other, title in [(a,1,2,"Alice private"),(b,2,1,"Bob private")]:
                with client.session_transaction() as session:
                    session["owner"] = owner
                response = client.get("/api/v1/me/applications", query_string={"owner":other})
                self.assertEqual(response.status_code,200)
                self.assertEqual([row["title"] for row in response.json["items"]],[title])
            self.assertEqual(app.test_client().get("/api/v1/me/applications?owner=1").status_code,401)


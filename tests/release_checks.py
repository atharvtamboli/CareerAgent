from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.main import create_api
from profile_app import create_app
from release_limits import reserve_search
from core.resume_profile import repair_spacing


class ReleaseTests(unittest.TestCase):
    def test_catalogue_cursor_and_external_links(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "jobs.sqlite"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE jobs(company,id,title,location,url,active)")
            db.executemany("INSERT INTO jobs VALUES(?,?,?,?,?,?)", [
                ("A","1","Developer","India","javascript:invalid",1),
                ("A","2","Developer","India","https://example.org",1)])
            db.commit()
            db.close()
            client = TestClient(create_api(path))
            self.assertEqual(client.get("/api/v1/health/ready").status_code,200)
            page = client.get("/api/v1/openings?limit=1").json()
            self.assertIsNone(page["items"][0]["employer_url"])
            cursor = page["next_cursor"]
            self.assertEqual(client.get("/api/v1/openings",params={"cursor":cursor}).json()["items"][0]["id"],"2")
            self.assertEqual(client.get("/api/v1/openings",params={"cursor":cursor,"q":"x"}).status_code,422)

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
            with patch.dict("os.environ",TAVILY_API_KEY="test"), patch("web_discovery.discover") as search:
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
            with patch("google_login.urlopen",side_effect=responses):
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
        from career import initialize, record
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

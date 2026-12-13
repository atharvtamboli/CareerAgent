"""Private, versioned application drafts grounded in confirmed profile text."""
import io
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from docx import Document
from flask import abort, g, redirect, render_template, request, session, url_for, send_file
from core.matching import eligibility
from job_description import description_points, highlights

STATES = ("Preparing", "Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn")


def make_kit(job, fields):
    skills = [s.strip() for s in re.split(r"[,;\n]", fields.get("skills", "")) if s.strip()]
    relevant = [s for s in skills if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", job["description"], re.I)]
    ordered = relevant + [s for s in skills if s not in relevant]
    sections = [fields.get("name", ""), "\n".join(fields.get(k, "") for k in ("email", "phone", "links") if fields.get(k))]
    for label, key in (("Summary", "summary"), ("Education", "education"), ("Degree", "degree"),
                       ("Projects", "projects"), ("Experience", "experience"), ("Certifications", "certifications"),
                       ("Languages", "languages"), ("Achievements", "achievements")):
        if fields.get(key):
            sections.append(label + "\n" + fields[key])
    if ordered:
        sections.insert(2, "Skills\n" + ", ".join(ordered))
    resume = "\n\n".join(s for s in sections if s)
    cover = f"Dear {job['company']} hiring team,\n\nI am applying for the {job['title']} position."
    if relevant:
        cover += "\n\nMy skills include " + ", ".join(relevant) + "."
    evidence = fields.get("projects") or fields.get("experience")
    if evidence:
        cover += "\n\nSelected experience from my profile\n" + evidence
    cover += "\n\nThank you for considering my application.\n" + fields.get("name", "")
    answers = "Relevant skills\n" + (", ".join(relevant) or "Review the role requirements and add supported evidence.")
    answers += "\n\nProject or experience example\n" + (evidence or "Add an example from your own experience.")
    conflicts, notes = eligibility(job, fields)
    checks = conflicts + notes
    for key in ("email", "education", "projects", "experience"):
        if not fields.get(key):
            checks.append(f"Review missing {key} details.")
    if not relevant:
        checks.append("No explicit skill overlap found. Review relevance before applying.")
    else:
        checks.append("Explicit skill overlap: " + ", ".join(relevant) + ".")
    for point in highlights(description_points(job["description"])):
        checks.append("Review employer requirement: " + point)
    return resume, cover, answers, checks


def register_applications(app, profilepath, jobpath):
    with closing(sqlite3.connect(profilepath)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS applications(
          id INTEGER PRIMARY KEY, owner INTEGER NOT NULL, company TEXT, job_id TEXT,
          title TEXT, url TEXT, description TEXT, status TEXT NOT NULL DEFAULT 'Preparing',
          UNIQUE(owner,company,job_id));
        CREATE TABLE IF NOT EXISTS application_versions(
          id INTEGER PRIMARY KEY, application INTEGER NOT NULL, resume TEXT, cover TEXT,
          answers TEXT, checks TEXT, reviewed INTEGER NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS application_events(
          id INTEGER PRIMARY KEY, application INTEGER, status TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS application_followups(application INTEGER PRIMARY KEY, due TEXT, next_action TEXT, notes TEXT);
        CREATE TABLE IF NOT EXISTS application_context(application INTEGER PRIMARY KEY, profile_revision INTEGER, job_snapshot TEXT, profile_snapshot TEXT, private_ref TEXT);
        """)

    def owned(identifier):
        row = g.db.execute("SELECT * FROM applications WHERE id=? AND owner=?",
                           (identifier, session.get("owner"))).fetchone()
        if row is None:
            abort(404)
        return row

    @app.get("/api/v1/me/applications")
    def application_list():
        owner = session.get("owner")
        if not owner:
            abort(401)
        before = request.args.get("before")
        params = [owner]
        condition = ""
        if before is not None:
            if not re.fullmatch(r"[1-9][0-9]{0,18}", before) or int(before) > 2**63 - 1:
                abort(422)
            condition = " AND id < ?"
            params.append(int(before))
        rows = g.db.execute("SELECT id,title,company,status FROM applications WHERE owner=?" +
                            condition + " ORDER BY id DESC LIMIT 26", params).fetchall()
        items = [dict(title=row["title"], company=row["company"], status=row["status"],
                      detail=url_for("application",identifier=row["id"])) for row in rows[:25]]
        return dict(items=items, next_cursor=str(rows[24]["id"]) if len(rows)>25 else None)

    @app.get("/applications")
    def applications():
        if "owner" not in session:
            return redirect(url_for("account"))
        rows = g.db.execute("SELECT * FROM applications WHERE owner=? ORDER BY id DESC",
                            (session["owner"],)).fetchall()
        return render_template("applications.html", rows=rows)

    @app.post("/applications/start")
    def start_application():
        if "owner" not in session:
            abort(403)
        profile = g.db.execute("SELECT * FROM profiles WHERE owner=?", (session["owner"],)).fetchone()
        if not profile or not profile["confirmed"]:
            return redirect(url_for("profile"))
        private_ref = request.form.get('private_ref','')
        if private_ref:
            notice = g.db.execute('SELECT data FROM private_opportunities WHERE owner=? AND fingerprint=?',(session['owner'],private_ref)).fetchone()
            job = dict(json.loads(notice[0]),id='private:'+private_ref) if notice else None
            existing = g.db.execute('SELECT a.id FROM applications a JOIN application_context c ON a.id=c.application WHERE a.owner=? AND c.private_ref=?',(session['owner'],private_ref)).fetchone()
            if notice and existing:
                return redirect(url_for('application',identifier=existing[0]))
        else:
            with closing(sqlite3.connect(jobpath)) as db:
                db.row_factory = sqlite3.Row
                job = db.execute("SELECT * FROM jobs WHERE company=? AND id=? AND active=1",
                                 (request.form.get("company"), request.form.get("job_id"))).fetchone()
        if job is None:
            abort(404)
        kit = make_kit(job, json.loads(profile["fields"]))
        with g.db:
            inserted = g.db.execute("""INSERT OR IGNORE INTO applications(owner,company,job_id,title,url,description)
              VALUES(?,?,?,?,?,?)""", (session["owner"], job["company"], job["id"], job["title"], job["url"], job["description"])).rowcount
            row = g.db.execute("SELECT id FROM applications WHERE owner=? AND company=? AND job_id=?",
                               (session["owner"], job["company"], job["id"])).fetchone()
            if inserted:
                g.db.execute("INSERT INTO application_versions(application,resume,cover,answers,checks,reviewed,created) VALUES(?,?,?,?,?,0,?)",
                             (row["id"], *kit[:3], json.dumps(kit[3]), datetime.now(timezone.utc).isoformat()))
                rev = g.db.execute('SELECT id FROM profile_revisions WHERE owner=? ORDER BY id DESC LIMIT 1',(session['owner'],)).fetchone()
                g.db.execute('INSERT INTO application_context VALUES(?,?,?,?,?)',(row['id'],rev[0] if rev else None,json.dumps(dict(job)),profile['fields'],private_ref or None))
        return redirect(url_for("application", identifier=row["id"]))

    @app.route("/applications/<int:identifier>", methods=["GET", "POST"])
    def application(identifier):
        row = owned(identifier)
        version = g.db.execute("SELECT * FROM application_versions WHERE application=? ORDER BY id DESC LIMIT 1",
                               (identifier,)).fetchone()
        if request.method == "POST":
            if request.form.get('action') == 'restore':
                prior = g.db.execute('SELECT * FROM application_versions WHERE application=? AND id=?',(identifier,request.form.get('version_id',type=int))).fetchone()
                if not prior:
                    abort(404)
                with g.db:
                    g.db.execute('INSERT INTO application_versions(application,resume,cover,answers,checks,reviewed,created) VALUES(?,?,?,?,?,0,?)',(identifier,prior['resume'],prior['cover'],prior['answers'],prior['checks'],datetime.now(timezone.utc).isoformat()))
                return redirect(url_for('application',identifier=identifier),code=303)
            status = request.form.get("status")
            values = [request.form.get(k, "").strip() for k in ("resume", "cover", "answers")]
            if request.form.get('action') == 'question':
                question = request.form.get('question','').strip()[:2000]
                if not question:
                    abort(400)
                context = g.db.execute('SELECT profile_snapshot FROM application_context WHERE application=?',(identifier,)).fetchone()
                facts = json.loads(context[0]) if context else {}
                terms = set(re.findall(r'\w+',question.casefold()))
                evidence = [(key,value) for key,value in facts.items() if key in ('projects','experience','skills','education','achievements') and value and len(terms.intersection(re.findall(r'\w+',value.casefold())))>=2]
                draft = '\n\nEmployer question: '+question+'\nEvidence to adapt:\n'+ ('\n'.join(f'{key}: {value}' for key,value in evidence) if evidence else 'No clear supporting evidence found. Add a truthful answer.')
                values[2] += draft
            if status not in STATES or any(len(v)>100000 for v in values) or not values[0]:
                abort(400)
            now = datetime.now(timezone.utc).isoformat()
            due = request.form.get('due','')
            if due:
                try:
                    due = datetime.strptime(due,'%Y-%m-%d').date().isoformat()
                except ValueError:
                    abort(400)
            with g.db:
                g.db.execute('BEGIN IMMEDIATE')
                expected = request.form.get('base_version',type=int)
                if expected is not None and expected != g.db.execute('SELECT max(id) FROM application_versions WHERE application=?',(identifier,)).fetchone()[0]:
                    abort(409,'A newer version exists. Reload before saving.')
                g.db.execute('INSERT OR REPLACE INTO application_followups VALUES(?,?,?,?)',(identifier,due,request.form.get('next_action','')[:500],request.form.get('notes','')[:4000]))
                g.db.execute("INSERT INTO application_versions(application,resume,cover,answers,checks,reviewed,created) VALUES(?,?,?,?,?,?,?)",
                             (identifier, *values, version["checks"], int(request.form.get("reviewed") == "yes" and request.form.get('action') != 'question'), now))
                if status != row["status"]:
                    g.db.execute("INSERT INTO application_events(application,status,created) VALUES(?,?,?)", (identifier,status,now))
                g.db.execute("UPDATE applications SET status=? WHERE id=?", (status,identifier))
            return redirect(url_for("application", identifier=identifier))
        versions = g.db.execute("SELECT id,created,reviewed FROM application_versions WHERE application=? ORDER BY id DESC", (identifier,)).fetchall()
        events = g.db.execute("SELECT * FROM application_events WHERE application=? ORDER BY id DESC", (identifier,)).fetchall()
        followup = g.db.execute('SELECT * FROM application_followups WHERE application=?',(identifier,)).fetchone()
        return render_template("application.html", item=row, version=version, versions=versions, states=STATES,followup=followup,
                               checks=json.loads(version["checks"]), points=highlights(description_points(row["description"])), events=events)

    @app.get("/applications/<int:identifier>/export/<int:version_id>/<kind>")
    def export_application(identifier, version_id, kind):
        owned(identifier)
        if kind not in ("resume", "cover", "answers"):
            abort(404)
        version = g.db.execute("SELECT * FROM application_versions WHERE id=? AND application=?", (version_id,identifier)).fetchone()
        if not version:
            abort(404)
        if not version["reviewed"]:
            abort(409, "Review and save this version before exporting.")
        doc = Document()
        for line in version[kind].splitlines():
            doc.add_paragraph(line)
        output = io.BytesIO()
        doc.save(output)
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=f"{kind}-v{version_id}.docx",
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

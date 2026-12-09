"""Private, consented placement and email imports."""
import csv
import hashlib
import io
import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit

from flask import abort, g, redirect, render_template, request, session, url_for
from matching import eligibility
from phase4 import deadline_for, PILOT_TZ

PREVIEW_LIFETIME = 24 * 60 * 60


def remove_imports(db, owner, fingerprint=None):
    """Remove notices and private application copies in the same transaction."""
    condition = 'a.owner=? AND c.private_ref IS NOT NULL'
    args = [owner]
    if fingerprint is not None:
        condition += ' AND c.private_ref=?'
        args.append(fingerprint)
    ids = [row[0] for row in db.execute('SELECT a.id FROM applications a JOIN application_context c ON a.id=c.application WHERE '+condition,args)]
    for identifier in ids:
        for table in ('application_versions','application_events','application_followups','application_context'):
            db.execute(f'DELETE FROM {table} WHERE application=?',(identifier,))
        db.execute('DELETE FROM applications WHERE id=? AND owner=?',(identifier,owner))
    if fingerprint is None:
        db.execute('DELETE FROM private_opportunities WHERE owner=?',(owner,))
    else:
        db.execute('DELETE FROM private_opportunities WHERE owner=? AND fingerprint=?',(owner,fingerprint))


def personal_notices(db, owner, fields, query="", mode="all", source="", job_type="", workplace=""):
    """Private notices remain explicitly unverified, even when eligibility rules pass."""
    import re
    if owner is None or mode == "profile" or workplace:
        return []
    today = datetime.now(PILOT_TZ).date().isoformat()
    rows = []
    for fingerprint, kind, raw in db.execute("SELECT fingerprint,kind,data FROM private_opportunities WHERE owner=?", (owner,)):
        job = json.loads(raw)
        if source and job['company'] != source:
            continue
        if job_type == 'internship' and not re.search(r'\bintern(?:ship)?\b', job['title'], re.I):
            continue
        if query and not all(word in ' '.join(job.values()).casefold() for word in query.casefold().split()):
            continue
        conflicts, notes = eligibility(job, fields)
        if job['deadline'] and job['deadline'] < today:
            conflicts = conflicts + ['Deadline passed']
        if mode == 'review' and conflicts or mode == 'excluded' and not conflicts:
            continue
        rows.append(dict(job=job, fingerprint=fingerprint, kind=kind, conflicts=conflicts, notes=notes))
    return sorted(rows, key=lambda row: row['job']['deadline'] or '9999')


def parse_import(kind, raw, form):
    if kind == "campus":
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not {"company", "title", "description"} <= set(reader.fieldnames or []):
            raise ValueError("CSV requires company,title,description; optional location,url,deadline.")
        records = list(reader)
    elif kind == "email":
        message = BytesParser(policy=policy.default).parsebytes(raw)
        body = message.get_body(preferencelist=("plain",))
        if body is None:
            raise ValueError("Use a plain-text email or paste the message.")
        records = [dict(company=form.get("company"), title=form.get("title") or str(message["Subject"] or ""),
                        description=body.get_content(), url=form.get("url"), deadline=form.get("deadline"), location=form.get("location"))]
    else:
        records = [dict(form)]
    if not records or len(records) > 500:
        raise ValueError("Import between 1 and 500 records.")
    cleaned = []
    for row in records:
        item = {key: (row.get(key) or "").strip() for key in ("company", "title", "description", "location", "url", "deadline")}
        if not all(item[key] for key in ("company", "title", "description")) or any(len(v)>50000 for v in item.values()):
            raise ValueError("Each opportunity needs company, title and description.")
        url = urlsplit(item["url"])
        if item["url"] and (url.scheme != "https" or not url.hostname or url.username or url.password):
            raise ValueError("Use an HTTPS listing link.")
        if item["deadline"]:
            item["deadline"] = datetime.strptime(item["deadline"], "%Y-%m-%d").date().isoformat()
        else:
            due = deadline_for(item["description"])
            item["deadline"] = due.isoformat() if due else ""
        cleaned.append(item)
    return cleaned


def register_integrations(app, dbpath):
    with closing(sqlite3.connect(dbpath)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS import_consent(owner INTEGER PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS private_opportunities(
          owner INTEGER, fingerprint TEXT, kind TEXT, data TEXT,
          PRIMARY KEY(owner,fingerprint));
        CREATE TABLE IF NOT EXISTS import_preview(owner INTEGER PRIMARY KEY, kind TEXT, data TEXT,
            expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS import_audit(owner INTEGER PRIMARY KEY, consent_at TEXT NOT NULL);
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if "expires" not in {row[1] for row in db.execute("PRAGMA table_info(import_preview)")}:
                db.execute("ALTER TABLE import_preview ADD COLUMN expires REAL NOT NULL DEFAULT 0")
                db.execute("UPDATE import_preview SET expires=?", (time.time() + PREVIEW_LIFETIME,))
            db.execute("CREATE INDEX IF NOT EXISTS import_preview_expiry ON import_preview(expires)")

    @app.route("/integrations", methods=["GET", "POST"])
    def integrations():
        owner = session.get("owner")
        if not owner:
            return redirect(url_for("account"))
        enabled = bool(g.db.execute("SELECT 1 FROM import_consent WHERE owner=?", (owner,)).fetchone())
        now = time.time()
        error = ""
        if request.method == "POST":
            action = request.form.get("action")
            if action == "revoke":
                from gmail_integration import disconnect
                with g.db:
                    disconnect()
                    remove_imports(g.db,owner)
                    g.db.execute("DELETE FROM import_consent WHERE owner=?", (owner,))
                    g.db.execute("DELETE FROM import_preview WHERE owner=?", (owner,))
                    g.db.execute("DELETE FROM import_audit WHERE owner=?", (owner,))
                return redirect(url_for("integrations"))
            if action == "consent":
                with g.db:
                    g.db.execute("INSERT OR IGNORE INTO import_consent VALUES(?)", (owner,))
                    g.db.execute("INSERT OR IGNORE INTO import_audit VALUES(?,?)", (owner,datetime.now(PILOT_TZ).isoformat()))
                return redirect(url_for("integrations"))
            if not enabled:
                abort(403)
            if action in ('confirm_preview','cancel_preview'):
                with g.db:
                    pending = g.db.execute('SELECT kind,data FROM import_preview WHERE owner=? AND expires>?',
                                           (owner, now)).fetchone()
                    if pending and action == 'confirm_preview':
                        for data in json.loads(pending['data']):
                            encoded = json.dumps(data,sort_keys=True)
                            fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
                            g.db.execute('INSERT OR IGNORE INTO private_opportunities VALUES(?,?,?,?)',(owner,fingerprint,pending['kind'],encoded))
                    g.db.execute('DELETE FROM import_preview WHERE owner=?',(owner,))
                return redirect(url_for('integrations'),code=303)
            if action == "delete":
                with g.db:
                    remove_imports(g.db,owner,request.form.get('fingerprint',''))
                return redirect(url_for("integrations"))
            if action == 'edit':
                fingerprint = request.form.get('fingerprint','')
                try:
                    data = parse_import('manual', b'', request.form)[0]
                    with g.db:
                        changed = g.db.execute('UPDATE private_opportunities SET data=? WHERE owner=? AND fingerprint=?',
                                               (json.dumps(data,sort_keys=True),owner,fingerprint)).rowcount
                    if not changed:
                        abort(404)
                    return redirect(url_for('integrations'),code=303)
                except ValueError as exc:
                    abort(400, description=str(exc))
            if action not in ("campus", "email", "manual"):
                abort(400)
            try:
                upload = request.files.get("file")
                raw = upload.read(2_000_001) if upload else b""
                if len(raw)>2_000_000:
                    raise ValueError("File exceeds 2 MB.")
                records = parse_import(action, raw, request.form)
                with g.db:
                    if request.form.get('preview') == '1':
                        g.db.execute('INSERT OR REPLACE INTO import_preview VALUES(?,?,?,?)',
                                     (owner, action, json.dumps(records), now + PREVIEW_LIFETIME))
                        return redirect(url_for('integrations'),code=303)
                    for data in records:
                        encoded = json.dumps(data, sort_keys=True)
                        fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
                        g.db.execute("INSERT OR IGNORE INTO private_opportunities VALUES(?,?,?,?)",
                                     (owner,fingerprint,action,encoded))
                return redirect(url_for("integrations"))
            except (ValueError, UnicodeError, csv.Error) as exc:
                error = str(exc)
        profile = g.db.execute("SELECT fields,confirmed FROM profiles WHERE owner=?", (owner,)).fetchone()
        fields = json.loads(profile["fields"]) if profile and profile["confirmed"] else {}
        rows = []
        for fingerprint, kind, data in g.db.execute("SELECT fingerprint,kind,data FROM private_opportunities WHERE owner=?", (owner,)):
            job = json.loads(data)
            conflicts, notes = eligibility(job, fields)
            rows.append(dict(job=job, fingerprint=fingerprint, kind=kind, conflicts=conflicts, notes=notes))
        rows.sort(key=lambda row: row["job"]["deadline"] or "9999")
        pending = g.db.execute('SELECT data FROM import_preview WHERE owner=? AND expires>?',
                               (owner, now)).fetchone()
        return render_template("integrations.html", enabled=enabled, rows=rows, error=error, preview=json.loads(pending[0]) if pending else [],
                               today=datetime.now(PILOT_TZ).date().isoformat())

"""Local account export and explicitly authorized deletion."""

import time
import json
from flask import (
    abort,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
    Response,
)
from werkzeug.security import check_password_hash

OWNER_TABLES = (
    "google_identities",
    "discovery_limits",
    "profiles",
    "profile_revisions",
    "resume_pending",
    "profile_vectors",
    "job_feedback",
    "career_alerts",
    "alert_reads",
    "alert_preferences",
    "job_reminders",
    "import_consent",
    "import_audit",
    "import_preview",
    "private_opportunities",
    "learning_plans",
    "applications",
)
CHILDREN = {
    "learning_tasks": ("plan", "learning_plans"),
    "application_versions": ("application", "applications"),
    "application_events": ("application", "applications"),
    "application_followups": ("application", "applications"),
    "application_context": ("application", "applications"),
}


def register_privacy(app):
    def account_row():
        row = g.db.execute(
            "SELECT id,email,password FROM accounts WHERE id=?", (session.get("owner"),)
        ).fetchone()
        if not row:
            abort(403)
        return row

    @app.route("/privacy", methods=["GET", "POST"])
    def privacy_page():
        account = account_row()
        owner = account["id"]
        import time

        recent_google = 0 <= time.time() - session.get("google_reauth", 0) <= 300
        if request.method == "GET":
            return render_template("privacy.html", recent_google=recent_google)
        if not recent_google and not check_password_hash(
            account["password"], request.form.get("password", "")[:256]
        ):
            abort(403, "Password confirmation failed.")
        tables = {
            r[0]
            for r in g.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        action = request.form.get("action")
        if action == "export":
            result = {"account": {"id": owner, "email": account["email"]}}
            for table in OWNER_TABLES:
                if table in tables and table != "profile_vectors":
                    result[table] = [
                        dict(r)
                        for r in g.db.execute(
                            "SELECT * FROM import_preview WHERE owner=? AND expires>?"
                            if table == "import_preview"
                            else f"SELECT * FROM {table} WHERE owner=?",
                            (owner, time.time())
                            if table == "import_preview"
                            else (owner,),
                        )
                    ]
            for table, (column, parent) in CHILDREN.items():
                if table in tables:
                    result[table] = [
                        dict(r)
                        for r in g.db.execute(
                            f"SELECT * FROM {table} WHERE {column} IN (SELECT id FROM {parent} WHERE owner=?)",
                            (owner,),
                        )
                    ]
            return Response(
                json.dumps(result, ensure_ascii=False, indent=2),
                mimetype="application/json",
                headers={
                    "Content-Disposition": 'attachment; filename="career-account.json"'
                },
            )
        if action != "delete" or request.form.get("confirm") != "DELETE":
            abort(400)
        from pilot.gmail_integration import disconnect

        with g.db:
            disconnect()
            for table, (column, parent) in CHILDREN.items():
                if table in tables:
                    g.db.execute(
                        f"DELETE FROM {table} WHERE {column} IN (SELECT id FROM {parent} WHERE owner=?)",
                        (owner,),
                    )
            for table in OWNER_TABLES:
                if table in tables:
                    g.db.execute(f"DELETE FROM {table} WHERE owner=?", (owner,))
            g.db.execute("INSERT INTO deleted_accounts VALUES(?)", (owner,))
            g.db.execute("DELETE FROM accounts WHERE id=?", (owner,))
        session.clear()
        return redirect(url_for("account"))

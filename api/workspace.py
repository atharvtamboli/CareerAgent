"""Private PostgreSQL API. Sessions carry opaque tokens only."""

import hashlib
import io
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from docx import Document
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    UploadFile,
    Form,
)
from pydantic import BaseModel, ConfigDict, Field
from psycopg import sql
from werkzeug.security import generate_password_hash, check_password_hash

from pilot.applications import make_kit
from pilot.integrations import parse_import
from core.matching import rank_jobs, eligibility, requirement_evidence
from core.privacy import OWNER_TABLES, CHILDREN
from core.resume_profile import FIELDS
from api.extraction import review, Review
from core.sandbox import limit_child

router = APIRouter(prefix="/api/v1")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier():
    return secrets.randbelow(2**52) + 1


def database(request: Request):
    if not getattr(request.app.state, "pool", None):
        raise HTTPException(503, "Workspace offline")
    with request.app.state.pool.connection() as db:
        yield db


# Attempts per minute. Anonymous callers share the address bucket, so it is a
# ceiling against spraying rather than a per-user quota; the identity bucket is
# the tight limit and is keyed by account id (signed in) or e-mail (sign-in).
ADDRESS_LIMIT = 60
IDENTITY_LIMIT = 15


def throttle(request, kind, identity="", per_address=True):
    """Bound attempts per target identity and, for anonymous calls, per address.

    Signed-in calls pass the account id as identity and per_address=False, so one
    client cannot exhaust a bucket shared by everyone behind the same proxy. The
    address is whatever uvicorn reports: behind a reverse proxy set
    FORWARDED_ALLOW_IPS to that proxy so the real client address is used.
    """
    keys = []
    if per_address:
        host = request.client.host if request.client else "unknown"
        keys.append((digest(kind + ":ip:" + host), ADDRESS_LIMIT))
    if identity:
        keys.append((digest(kind + ":id:" + identity), IDENTITY_LIMIT))
    with request.app.state.limits.connection() as db:
        db.execute("DELETE FROM rate_limits WHERE expires<now()")
        for key, limit in keys:
            attempts = db.execute(
                """INSERT INTO rate_limits VALUES(%s,1,now()+interval '1 minute')
                ON CONFLICT(bucket) DO UPDATE SET attempts=rate_limits.attempts+1 RETURNING attempts""",
                (key,),
            ).fetchone()["attempts"]
            if attempts > limit:
                raise HTTPException(429, "Try again in a minute")


def session_cookie():
    """Cookie name. The __Host- prefix needs Secure and Path=/, so production only."""
    return "__Host-career" if os.getenv("CAREER_ENV") == "production" else "career"


def session_digest(request):
    return digest(request.cookies.get(session_cookie(), ""))


def clear_session(response):
    """Browsers ignore a __Host- deletion unless it is also marked Secure."""
    response.delete_cookie(
        session_cookie(),
        path="/",
        secure=os.getenv("CAREER_ENV") == "production",
        httponly=True,
        samesite="lax",
    )


def owner(request: Request, db=Depends(database)):
    row = db.execute(
        "SELECT owner FROM sessions WHERE digest=%s AND expires>now()",
        (session_digest(request),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Sign in")
    return row["owner"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=10000)


class Credentials(Input):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=256)


@router.post("/auth/{action}")
def auth(
    action: Literal["register", "login"],
    body: Credentials,
    request: Request,
    response: Response,
    db=Depends(database),
):
    email = body.email.casefold()
    throttle(request, "auth", email)

    if action == "register":
        uid = identifier()
        if not db.execute(
            "INSERT INTO accounts VALUES(%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
            (uid, email, generate_password_hash(body.password)),
        ).fetchone():
            raise HTTPException(409, "Unable to register")
        db.execute("INSERT INTO profiles(owner,fields) VALUES(%s,'{}')", (uid,))
    else:
        account = db.execute(
            "SELECT * FROM accounts WHERE email=%s", (email,)
        ).fetchone()
        if not account or not check_password_hash(
            account["password"] or "", body.password
        ):
            raise HTTPException(401, "Invalid credentials")
        uid = account["id"]
    issue_session(request, response, db, uid)
    return {"email": email}


def issue_session(request, response, db, uid):
    token = secrets.token_urlsafe(40)
    db.execute(
        "DELETE FROM sessions WHERE expires<now() OR digest=%s",
        (session_digest(request),),
    )
    db.execute(
        "INSERT INTO sessions VALUES(%s,%s,now()+interval '8 hours')",
        (digest(token), uid),
    )
    response.set_cookie(
        session_cookie(),
        token,
        path="/",
        secure=os.getenv("CAREER_ENV") == "production",
        httponly=True,
        samesite="lax",
        max_age=28800,
    )


@router.post("/logout")
def logout(request: Request, response: Response, db=Depends(database)):
    db.execute(
        "DELETE FROM sessions WHERE digest=%s",
        (session_digest(request),),
    )
    clear_session(response)
    return {"signed_out": True}


@router.get("/me/profile")
def profile(uid=Depends(owner), db=Depends(database)):
    row = db.execute("SELECT * FROM profiles WHERE owner=%s", (uid,)).fetchone()
    return dict(
        fields=json.loads(row["fields"]),
        confirmed=bool(row["confirmed"]),
        evidence=row["evidence"],
    )


@router.post("/resumes/review", response_model=Review)
async def review_pdf(
    request: Request, response: Response, uid=Depends(owner), db=Depends(database)
):
    from api.bloom.api.resumes import parse_upload
    from starlette.concurrency import run_in_threadpool

    if request.headers.get("x-resume-consent") != "1":
        raise HTTPException(403, "Consent required")
    await run_in_threadpool(throttle, request, "resume", str(uid), False)
    result = await parse_upload(request, response)
    draft = await run_in_threadpool(review, result.text)
    await run_in_threadpool(
        db.execute,
        "INSERT INTO resume_pending VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET evidence=excluded.evidence",
        (uid, result.text),
    )
    return draft.model_copy(update={"pages_without_text": result.pages_without_text})


@router.post("/me/resume", response_model=Review)
def resume(
    request: Request,
    file: UploadFile,
    consent: bool = Form(),
    uid=Depends(owner),
    db=Depends(database),
):
    if not consent:
        raise HTTPException(403, "Consent required")
    throttle(request, "resume", str(uid), False)
    ext = Path(file.filename or "").suffix.lower()
    raw = file.file.read(2097153)
    if len(raw) > 2097152:
        raise HTTPException(413)
    if ext not in {".txt", ".docx"}:
        raise HTTPException(415)
    try:
        evidence = subprocess.run(
            [sys.executable, "-m", "pilot.profile_app", "--extract", "cv" + ext],
            input=raw,
            capture_output=True,
            check=True,
            timeout=20,
            cwd=str(Path(__file__).resolve().parents[1]),
            preexec_fn=limit_child if os.name == "posix" else None,
        ).stdout.decode()
    except subprocess.SubprocessError:
        raise HTTPException(422, "Unable to read resume")
    db.execute(
        "INSERT INTO resume_pending VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET evidence=excluded.evidence",
        (uid, evidence),
    )
    return review(evidence)


class Profile(Input):
    fields: dict[str, str] = Field(min_length=1, max_length=40)
    confirm: Literal[True]


@router.put("/me/profile")
def confirm(body: Profile, uid=Depends(owner), db=Depends(database)):
    f = body.fields
    if set(f) - FIELDS.keys() or len(json.dumps(f)) > 120000:
        raise HTTPException(422, "Unknown or oversized profile")
    for k, low, high in [
        ("year", 1950, 2100),
        ("graduation_month", 1, 12),
        ("experience_years", 0, 90),
        ("backlogs", 0, 100),
    ]:
        if f.get(k) and (
            not f[k].isascii()
            or not f[k].isdigit()
            or len(f[k]) > 4
            or not low <= int(f[k]) <= high
        ):
            raise HTTPException(422, "Check " + k)
    draft = db.execute(
        "DELETE FROM resume_pending WHERE owner=%s RETURNING evidence", (uid,)
    ).fetchone()
    evidence = draft["evidence"] if draft else profile(uid, db)["evidence"]
    db.execute(
        "UPDATE profiles SET fields=%s,evidence=%s,confirmed=1 WHERE owner=%s",
        (json.dumps(f), evidence, uid),
    )
    db.execute(
        "INSERT INTO profile_revisions VALUES(%s,%s,%s,%s,'{}',%s)",
        (identifier(), uid, json.dumps(f), evidence, now()),
    )
    return profile(uid, db)


def safe(row):
    try:
        u = urlsplit(row["url"] or "")
        return bool(
            u.scheme == "https" and u.hostname and not u.username and not u.password
        )
    except ValueError:
        return False


def job(db, company, jid):
    row = db.execute(
        "SELECT * FROM catalogue_jobs WHERE active AND company=%s AND id=%s",
        (company, jid),
    ).fetchone()
    if not row or not safe(row):
        raise HTTPException(404)
    row["description"] = row["description"] or ""
    return row


@router.get("/me/job")
@router.get("/me/jobs/{company}/{jid}")
def detail(company: str, jid: str, uid=Depends(owner), db=Depends(database)):
    row = job(db, company, jid)
    return dict(
        job=row,
        requirements=requirement_evidence(
            row, *eligibility(row, profile(uid, db)["fields"])
        ),
    )


@router.get("/me/matches")
def matches(
    bucket: Literal["recommended", "review", "excluded"] = "recommended",
    uid=Depends(owner),
    db=Depends(database),
):
    p = profile(uid, db)
    if not p["confirmed"]:
        return dict(confirmed=False, items=[])
    import re

    search = (
        " | ".join(
            sorted(
                set(
                    re.findall(
                        r"[a-z0-9]{2,40}",
                        (
                            p["fields"].get("skills", "")
                            + " "
                            + p["fields"].get("roles", "")
                        ).lower(),
                    )
                )
            )[:40]
        )
        or "emptyquery"
    )
    rows = db.execute(
        """SELECT j.*,coalesce(j.description,'') AS description,coalesce(j.location,'') AS location,
        ts_rank_cd(to_tsvector('simple',coalesce(title,'') || ' ' || coalesce(description,'')),
        to_tsquery('simple',%s)) AS relevance FROM catalogue_jobs j
    WHERE active AND NOT EXISTS(SELECT 1 FROM job_feedback f WHERE f.owner=%s AND f.company=j.company AND f.job_id=j.id AND state='dismissed')
    ORDER BY relevance DESC,seen DESC NULLS LAST,company,id LIMIT 1000""",
        (search, uid),
    ).fetchall()
    result = rank_jobs(
        [r for r in rows if safe(r)],
        p["fields"],
        "",
        True,
        use_semantics=True,
        lexical_rank={
            (r["company"], r["id"]): 1 / (60 + i)
            for i, r in enumerate(rows, 1)
            if r["relevance"] > 0
        },
        bucket=bucket,
    )
    return dict(
        confirmed=True,
        items=[
            dict(
                job=r,
                skills=s,
                requirements=requirement_evidence(r, *eligibility(r, p["fields"])),
            )
            for r, s, _ in result[:50]
        ],
    )


class Role(Input):
    company: str = Field(min_length=1, max_length=200)
    job_id: str = Field(min_length=1, max_length=200)


class Feedback(Role):
    state: Literal["saved", "dismissed", "clear"]
    reminder: date | None = None


@router.put("/me/roles")
def feedback(body: Feedback, uid=Depends(owner), db=Depends(database)):
    job(db, body.company, body.job_id)
    key = (uid, body.company, body.job_id)
    db.execute(
        "DELETE FROM job_feedback WHERE owner=%s AND company=%s AND job_id=%s", key
    )
    db.execute(
        "DELETE FROM job_reminders WHERE owner=%s AND company=%s AND job_id=%s", key
    )
    if body.state != "clear":
        db.execute("INSERT INTO job_feedback VALUES(%s,%s,%s,%s)", (*key, body.state))
    if body.reminder:
        db.execute(
            "INSERT INTO job_reminders VALUES(%s,%s,%s,%s)",
            (*key, body.reminder.isoformat()),
        )
    return body


@router.get("/me/roles")
def roles(uid=Depends(owner), db=Depends(database)):
    return db.execute("SELECT * FROM job_feedback WHERE owner=%s", (uid,)).fetchall()


def owned(db, uid, aid):
    row = db.execute(
        "SELECT * FROM applications WHERE owner=%s AND id=%s FOR UPDATE", (uid, aid)
    ).fetchone()
    if not row:
        raise HTTPException(404)
    return row


class Kit(Input):
    resume: str
    cover: str
    answers: str
    reviewed: bool
    status: Literal[
        "Preparing",
        "Applied",
        "Assessment",
        "Interview",
        "Offer",
        "Rejected",
        "Withdrawn",
    ] = "Preparing"
    due: date | None = None


@router.put("/me/applications/{aid}")
def edit(aid: int, body: Kit, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    db.execute(
        "UPDATE applications SET status=%s WHERE id=%s AND owner=%s",
        (body.status, aid, uid),
    )
    db.execute(
        "INSERT INTO application_events VALUES(%s,%s,%s,%s)",
        (identifier(), aid, body.status, now()),
    )
    db.execute(
        "INSERT INTO application_followups(application,due) VALUES(%s,%s) ON CONFLICT(application) DO UPDATE SET due=excluded.due",
        (aid, body.due.isoformat() if body.due else ""),
    )
    vid = identifier()
    db.execute(
        "INSERT INTO application_versions VALUES(%s,%s,%s,%s,%s,'[]',%s,%s)",
        (vid, aid, body.resume, body.cover, body.answers, int(body.reviewed), now()),
    )
    return {"id": aid, "version": vid}


@router.post("/me/applications")
def create(body: Role, uid=Depends(owner), db=Depends(database)):
    row = job(db, body.company, body.job_id)
    p = profile(uid, db)
    if not p["confirmed"]:
        raise HTTPException(409, "Confirm profile first")
    aid = identifier()
    if not db.execute(
        "INSERT INTO applications(id,owner,company,job_id,title,url,description) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
        (
            aid,
            uid,
            body.company,
            body.job_id,
            row["title"],
            row["url"],
            row["description"],
        ),
    ).fetchone():
        raise HTTPException(409)
    resume, cover, answers, checks = make_kit(row, p["fields"])
    db.execute(
        "INSERT INTO application_versions VALUES(%s,%s,%s,%s,%s,%s,0,%s)",
        (identifier(), aid, resume, cover, answers, json.dumps(checks), now()),
    )
    return {"id": aid, "checks": checks}


@router.get("/me/applications")
def tracker(uid=Depends(owner), db=Depends(database)):
    return dict(
        items=db.execute(
            "SELECT * FROM applications WHERE owner=%s ORDER BY id DESC", (uid,)
        ).fetchall()
    )


@router.get("/me/applications/{aid}")
def versions(aid: int, uid=Depends(owner), db=Depends(database)):
    application = owned(db, uid, aid)
    followup = db.execute(
        "SELECT due FROM application_followups WHERE application=%s", (aid,)
    ).fetchone()
    application["due"] = followup["due"] if followup else ""
    return dict(
        application=application,
        versions=db.execute(
            "SELECT * FROM application_versions WHERE application=%s ORDER BY created DESC",
            (aid,),
        ).fetchall(),
    )


@router.get("/me/applications/{aid}/{vid}/docx")
def docx(aid: int, vid: int, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    v = db.execute(
        "SELECT * FROM application_versions WHERE application=%s AND id=%s AND reviewed=1",
        (aid, vid),
    ).fetchone()
    if not v:
        raise HTTPException(404)
    doc = Document()
    for key in ("resume", "cover", "answers"):
        doc.add_paragraph(v[key] or "")
    buf = io.BytesIO()
    doc.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=kit.docx"},
    )


@router.get("/me/calendar")
def agenda(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        """SELECT company title,due FROM job_reminders WHERE owner=%s
    UNION ALL SELECT title,due FROM applications a JOIN application_followups f ON a.id=f.application WHERE a.owner=%s AND due<>''
    UNION ALL SELECT skill,due FROM learning_plans p JOIN learning_tasks t ON p.id=t.plan WHERE p.owner=%s AND completed=0 ORDER BY due""",
        (uid, uid, uid),
    ).fetchall()


@router.get("/me/calendar.ics")
def calendar(uid=Depends(owner), db=Depends(database)):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CareerAgent//EN"]
    for event in agenda(uid, db):
        try:
            day = date.fromisoformat(event["due"] or "").strftime("%Y%m%d")
        except ValueError:
            continue

        title = (
            " ".join(event["title"].splitlines())
            .replace("\\", "\\\\")
            .replace(",", "\\,")
            .replace(";", "\\;")
        )
        lines.extend(
            [
                "BEGIN:VEVENT",
                "UID:" + digest(day + title),
                "DTSTAMP:" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                "DTSTART;VALUE=DATE:" + day,
                "SUMMARY:" + title,
                "END:VEVENT",
            ]
        )
    return Response(
        "\r\n".join(lines + ["END:VCALENDAR", ""]), media_type="text/calendar"
    )


class Notice(Input):
    consent: Literal[True]
    kind: Literal["email", "campus", "paste"]
    raw: str = Field(max_length=100000)
    fields: dict[str, str] = Field(max_length=6)


@router.post("/me/imports")
def notices(body: Notice, uid=Depends(owner), db=Depends(database)):
    try:
        rows = parse_import(body.kind, body.raw.encode(), body.fields)
    except (ValueError, LookupError):
        raise HTTPException(422, "Invalid notice")
    for row in rows:
        if not safe(row):
            raise HTTPException(422, "Provide a source link")
        data = json.dumps(row, sort_keys=True)
        db.execute(
            "INSERT INTO private_opportunities VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (uid, digest(data), body.kind, data),
        )
    db.execute("INSERT INTO import_consent VALUES(%s) ON CONFLICT DO NOTHING", (uid,))
    db.execute(
        "INSERT INTO import_audit VALUES(%s,%s) ON CONFLICT(owner) DO UPDATE SET consent_at=excluded.consent_at",
        (uid, now()),
    )
    return rows


@router.get("/sources")
def sources(uid=Depends(owner), db=Depends(database)):
    if str(uid) not in os.getenv("CAREER_OPERATOR_IDS", "").split(","):
        raise HTTPException(403)
    return db.execute(
        "SELECT company,attempted,error IS NULL AS healthy FROM health ORDER BY company"
    ).fetchall()


class Password(Input):
    password: str = Field(max_length=256)
    confirmation: str = ""


@router.post("/me/privacy/{action}")
def privacy(
    action: Literal["export", "delete"],
    body: Password,
    request: Request,
    response: Response,
    uid=Depends(owner),
    db=Depends(database),
):
    throttle(request, "privacy", str(uid), False)
    account = db.execute(
        "SELECT * FROM accounts WHERE id=%s FOR UPDATE", (uid,)
    ).fetchone()
    if not account or not check_password_hash(account["password"] or "", body.password):
        raise HTTPException(403)
    if action == "delete":
        if body.confirmation != "DELETE":
            raise HTTPException(422)
        db.execute("INSERT INTO deleted_accounts VALUES(%s)", (uid,))
        db.execute("DELETE FROM accounts WHERE id=%s", (uid,))
        clear_session(response)
        return {"deleted": True}
    result = {"email": account["email"]}
    result["purchases"] = db.execute(
        "SELECT id,amount,state FROM purchases WHERE owner=%s", (uid,)
    ).fetchall()
    for t in OWNER_TABLES:
        if t != "profile_vectors":
            result[t] = db.execute(
                sql.SQL("SELECT * FROM {} WHERE owner=%s").format(sql.Identifier(t)),
                (uid,),
            ).fetchall()
    for t, (key, parent) in CHILDREN.items():
        result[t] = db.execute(
            sql.SQL(
                "SELECT * FROM {} WHERE {} IN (SELECT id FROM {} WHERE owner=%s)"
            ).format(*map(sql.Identifier, (t, key, parent))),
            (uid,),
        ).fetchall()
    return result


class Practice(Role):
    due: date
    question: str = Field(default="", max_length=1000)
    local_consent: bool = False


@router.post("/me/practice")
def practice(
    body: Practice, request: Request, uid=Depends(owner), db=Depends(database)
):
    from pilot.coach import skill_evidence
    from pilot.ai_gateway import coach_response, enabled
    from pilot.job_description import description_points

    throttle(request, "coach", str(uid), False)
    p = profile(uid, db)
    if not p["confirmed"]:
        raise HTTPException(409, "Confirm your profile")
    j = job(db, body.company, body.job_id)
    evidence = skill_evidence(j, p["fields"])
    revision = digest(j["description"] + json.dumps(p["fields"], sort_keys=True))
    plan = db.execute(
        """INSERT INTO learning_plans VALUES(%s,%s,%s,%s,%s,%s,1,%s)
        ON CONFLICT(owner,company,job_id,revision) DO NOTHING RETURNING id""",
        (identifier(), uid, body.company, body.job_id, revision, j["title"], now()),
    ).fetchone()
    if plan:
        for row in evidence[:5] or [
            dict(skill=j["title"], excerpt=j["description"][:500])
        ]:
            db.execute(
                "INSERT INTO learning_tasks(id,plan,skill,objective,due) VALUES(%s,%s,%s,%s,%s)",
                (
                    identifier(),
                    plan["id"],
                    row["skill"],
                    "Explain a real example or identify a gap for: " + row["excerpt"],
                    body.due.isoformat(),
                ),
            )
    advice = None
    if body.local_consent and enabled() and body.question:
        try:
            advice = coach_response(
                j, p["fields"], body.question, description_points(j["description"])
            )
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return dict(
        evidence=evidence,
        advice=advice
        or "Pick one requirement. Describe what you did, how you tested it and what you still need to learn.",
    )


@router.get("/me/learning-plans")
def plans(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        """SELECT p.title,p.company,p.job_id,t.* FROM learning_plans p JOIN learning_tasks t ON t.plan=p.id WHERE p.owner=%s ORDER BY t.due,t.id""",
        (uid,),
    ).fetchall()


@router.put("/me/tasks/{task}")
def complete(task: int, completed: bool, uid=Depends(owner), db=Depends(database)):
    if not db.execute(
        "UPDATE learning_tasks SET completed=%s WHERE id=%s AND plan IN (SELECT id FROM learning_plans WHERE owner=%s) RETURNING id",
        (int(completed), task, uid),
    ).fetchone():
        raise HTTPException(404)
    return dict(completed=completed)


@router.get("/me/imports")
def inbox(uid=Depends(owner), db=Depends(database)):
    return [
        json.loads(row["data"])
        for row in db.execute(
            "SELECT data FROM private_opportunities WHERE owner=%s", (uid,)
        )
    ]


@router.delete("/me/imports")
def revoke(uid=Depends(owner), db=Depends(database)):
    db.execute(
        "DELETE FROM applications WHERE owner=%s AND id IN (SELECT application FROM application_context WHERE private_ref IS NOT NULL)",
        (uid,),
    )
    for name in (
        "import_consent",
        "import_audit",
        "import_preview",
        "private_opportunities",
    ):
        db.execute(
            sql.SQL("DELETE FROM {} WHERE owner=%s").format(sql.Identifier(name)),
            (uid,),
        )
    return {"revoked": True}


@router.get("/me/revisions")
def revisions(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        "SELECT id,created,fields,evidence FROM profile_revisions WHERE owner=%s ORDER BY created DESC",
        (uid,),
    ).fetchall()


@router.post("/me/applications/{aid}/{vid}/restore")
def restore(aid: int, vid: int, uid=Depends(owner), db=Depends(database)):
    owned(db, uid, aid)
    result = db.execute(
        """INSERT INTO application_versions(id,application,resume,cover,answers,checks,reviewed,created)
    SELECT %s,application,resume,cover,answers,checks,0,%s FROM application_versions WHERE id=%s AND application=%s RETURNING id""",
        (identifier(), now(), vid, aid),
    ).fetchone()
    if not result:
        raise HTTPException(404)
    return result


@router.get("/me/alerts")
def alerts(uid=Depends(owner), db=Depends(database)):
    rows = db.execute(
        """SELECT a.*, r.owner IS NOT NULL AS read FROM career_alerts a LEFT JOIN alert_reads r
      USING(owner,company,job_id,kind,marker) WHERE a.owner=%s ORDER BY created DESC LIMIT 100""",
        (uid,),
    ).fetchall()
    return [r for r in rows if safe(r)]


@router.post("/me/alerts/read")
def mark_read(uid=Depends(owner), db=Depends(database)):
    result = db.execute(
        """INSERT INTO alert_reads SELECT owner,company,job_id,kind,marker FROM career_alerts WHERE owner=%s ON CONFLICT DO NOTHING""",
        (uid,),
    )
    return {"marked": result.rowcount}


class Source(Input):
    company: str = Field(min_length=1, max_length=200)


@router.post("/sources/refresh")
def refresh(body: Source, uid=Depends(owner), db=Depends(database)):
    from pilot.career import SOURCES

    if str(uid) not in os.getenv("CAREER_OPERATOR_IDS", "").split(","):
        raise HTTPException(403)
    if body.company not in SOURCES or body.company not in os.getenv(
        "CAREER_APPROVED_SOURCES", ""
    ).split(","):
        raise HTTPException(422)
    db.execute(
        "INSERT INTO source_tasks(company,state) VALUES(%s,'queued') ON CONFLICT DO NOTHING",
        (body.company,),
    )
    return {"scheduled": True}


class Preferences(Input):
    matches: bool
    deadlines: bool


@router.get("/me/preferences")
def preferences(uid=Depends(owner), db=Depends(database)):
    row = db.execute(
        "SELECT matches,deadlines FROM alert_preferences WHERE owner=%s", (uid,)
    ).fetchone()
    return Preferences(**row) if row else Preferences(matches=True, deadlines=True)


@router.put("/me/preferences")
def configure(body: Preferences, uid=Depends(owner), db=Depends(database)):
    db.execute(
        """INSERT INTO alert_preferences(owner,matches,deadlines) VALUES(%s,%s,%s) ON CONFLICT(owner)
    DO UPDATE SET matches=excluded.matches,deadlines=excluded.deadlines""",
        (uid, int(body.matches), int(body.deadlines)),
    )
    return body


class Watch(Input):
    companies: list[str] = Field(default_factory=list, max_length=250)
    role: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=200)
    college: str = Field(default="", max_length=200)
    early: bool = False
    days: str = Field(default="1", pattern=r"^(all|[0-9]{1,3})$")
    auto: bool = False


@router.get("/me/watch")
def watch(uid=Depends(owner), db=Depends(database)):
    row = db.execute(
        "SELECT journey FROM alert_preferences WHERE owner=%s", (uid,)
    ).fetchone()
    return row["journey"] if row else {}


@router.put("/me/watch")
def update_watch(body: Watch, uid=Depends(owner), db=Depends(database)):
    from pilot.career import SOURCES

    if set(body.companies) - SOURCES.keys():
        raise HTTPException(422, "Unknown company")
    db.execute(
        """INSERT INTO alert_preferences(owner,journey) VALUES(%s,%s::jsonb)
    ON CONFLICT(owner) DO UPDATE SET journey=excluded.journey""",
        (uid, body.model_dump_json()),
    )
    return body


@router.get("/me/watch/history")
def history(uid=Depends(owner), db=Depends(database)):
    rows = db.execute(
        """SELECT a.title,a.company,a.url,j.location,j.posted_at FROM career_alerts a
    JOIN catalogue_jobs j ON j.company=a.company AND j.id=a.job_id WHERE a.owner=%s AND a.kind='match'
    ORDER BY a.created DESC LIMIT 200""",
        (uid,),
    ).fetchall()
    cfg = Watch(**watch(uid, db))
    return [listing(r) for r in rows if safe(r) and accepts(listing(r), cfg)]


@router.post("/me/watch/claim")
def claim(uid=Depends(owner), db=Depends(database)):
    prefs = watch(uid, db)
    if not prefs.get("auto"):
        return {"count": 0}
    rows = db.execute(
        """UPDATE career_alerts a SET desktop_claimed=true FROM catalogue_jobs j
    WHERE a.owner=%s AND a.kind='match' AND NOT a.desktop_claimed AND a.company=j.company AND a.job_id=j.id
    AND j.active AND NOT EXISTS (SELECT 1 FROM alert_reads r WHERE r.owner=a.owner AND r.company=a.company
    AND r.job_id=a.job_id AND r.kind=a.kind AND r.marker=a.marker)
    RETURNING a.title,a.company,a.url,j.location,j.posted_at""",
        (uid,),
    ).fetchall()
    return {
        "count": sum(accepts(listing(row), Watch(**prefs)) for row in rows if safe(row))
    }


def accepts(job, p):
    if p.companies and job["company"] not in p.companies:
        return False
    if p.early and not job["early_career"]:
        return False
    if (
        p.role.strip().casefold() not in job["title"].casefold()
        or p.location.strip().casefold() not in job["location"].casefold()
    ):
        return False
    if p.days == "all":
        return True
    try:
        age = (
            datetime.now(timezone.utc) - datetime.fromisoformat(job["posted_at"])
        ).total_seconds()
        return 0 <= age <= int(p.days) * 86400
    except (ValueError, TypeError):
        return False


def listing(row):
    from api.bloom.providers.jobs import EARLY
    from pilot.career import SOURCES

    return dict(
        title=row["title"],
        company=row["company"],
        location=row["location"] or "",
        url=row["url"],
        posted_at=row["posted_at"],
        source=SOURCES.get(row["company"], ("Employer",))[0],
        skills=[],
        early_career=bool(EARLY.search(row["title"])),
    )


@router.get("/jobs/directory")
def directory():
    from pilot.career import DIRECTORY, SOURCES

    return {**dict.fromkeys(SOURCES, []), **DIRECTORY}


# The public feed is unauthenticated: bound the response instead of the caller.
FEED_LIMIT = 3000


@router.get("/jobs/feed")
def feed(request: Request):
    from pilot.career import SOURCES
    import sqlite3
    from contextlib import closing

    pool = getattr(request.app.state, "pool", None)
    if pool:
        with pool.connection() as db:
            rows = db.execute(
                "SELECT company,title,location,url,posted_at FROM catalogue_jobs WHERE active ORDER BY posted_at DESC NULLS LAST,company,id LIMIT %s",
                (FEED_LIMIT,),
            ).fetchall()
    else:
        try:
            with closing(
                sqlite3.connect(
                    request.app.state.catalogue.resolve().as_uri() + "?mode=ro",
                    uri=True,
                )
            ) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute(
                    """SELECT company,title,location,url,json_extract(data,'$.published_at') AS posted_at
                FROM jobs LEFT JOIN job_metadata USING(company,id) WHERE active=1 ORDER BY posted_at DESC,company,id LIMIT ?""",
                    (FEED_LIMIT,),
                ).fetchall()
        except sqlite3.Error:
            raise HTTPException(503, "Run the catalogue worker first")
    return dict(
        jobs=[listing(r) for r in rows if safe(r)],
        companies=sorted(SOURCES),
        careers=directory(),
        unavailable=[],
        checked_at=now(),
    )


class Progress(Input):
    answers: dict[str, Literal["known", "long"]] = Field(
        default_factory=dict, max_length=300
    )
    done: list[str] = Field(default_factory=list, max_length=500)


@router.put("/me/progress")
def progress(body: Progress, uid=Depends(owner), db=Depends(database)):
    if len(body.model_dump_json()) > 50000:
        raise HTTPException(413)
    db.execute(
        """INSERT INTO alert_preferences(owner,progress) VALUES(%s,%s::jsonb)
    ON CONFLICT(owner) DO UPDATE SET progress=excluded.progress""",
        (uid, body.model_dump_json()),
    )
    return body


@router.get("/me/journey")
def journey(uid=Depends(owner), db=Depends(database)):
    import re
    from pilot.learning_resources import RESOURCES

    p = profile(uid, db)
    if not p["confirmed"]:
        raise HTTPException(409, "Confirm your profile first")
    state = db.execute(
        "SELECT progress FROM alert_preferences WHERE owner=%s", (uid,)
    ).fetchone()
    skills = {
        s.strip().casefold(): dict(
            name=s.strip(), state="known", evidence="Confirmed profile"
        )
        for s in re.split(r"[,;\n]", p["fields"].get("skills", ""))
        if s.strip()
    }
    jobs = []
    plans = []
    for bucket in ("recommended", "review"):
        for item in matches(bucket, uid, db)["items"]:
            j = item["job"]
            key = json.dumps(
                [j["company"], j["id"]], ensure_ascii=False, separators=(",", ":")
            )
            gaps = [
                s
                for s in RESOURCES
                if s.casefold() not in skills
                or skills[s.casefold()]["state"] != "known"
                if re.search(
                    r"(?<!\w)" + re.escape(s) + r"(?!\w)",
                    j["description"] + " " + j["title"],
                    re.I,
                )
            ]
            for s in gaps:
                skills.setdefault(
                    s.casefold(),
                    dict(
                        name=s,
                        state="unknown",
                        evidence="Mentioned by "
                        + j["company"]
                        + ". Confirm your experience.",
                    ),
                )
            tier = (
                "review"
                if bucket == "review"
                else "green"
                if not gaps
                else "yellow"
                if len(gaps) == 1
                else "red"
            )
            jobs.append(
                dict(
                    id=key,
                    title=j["title"],
                    company=j["company"],
                    location=j["location"],
                    type="Employer listing",
                    tier=tier,
                    reason="Matched skills: "
                    + (", ".join(item["skills"]) or "No direct skill overlap"),
                    skills=item["skills"],
                    required=gaps,
                    preferred=[],
                    eligibility="review" if bucket == "review" else "met",
                    freshness=(j.get("posted_at") or "Undated")[:10],
                    description=j["description"],
                )
            )
            if gaps and bucket == "recommended" and len(plans) < 2:
                tasks = [
                    dict(
                        title=RESOURCES[s]["title"],
                        hours=RESOURCES[s]["hours"],
                        skill=s,
                        resource=RESOURCES[s]["url"],
                    )
                    for s in gaps
                ]
                plans.append(
                    dict(
                        jobId=key,
                        prerequisites=RESOURCES[gaps[0]]["prerequisite"],
                        tasks=tasks,
                        project=dict(
                            title="Practice for " + j["title"],
                            difficulty="Self-paced",
                            hours=sum(t["hours"] for t in tasks),
                            description="Prepare a small example demonstrating each skill mentioned in this listing.",
                            milestones=[t["title"] for t in tasks],
                            deliverable="A documented example with reproducible results",
                            jobIds=[key],
                            skills=gaps,
                        ),
                    )
                )
    return dict(
        skills=list(skills.values()),
        jobs=jobs,
        plans=plans,
        progress=state["progress"] if state else {},
        saved=[
            json.dumps(
                [r["company"], r["job_id"]], ensure_ascii=False, separators=(",", ":")
            )
            for r in roles(uid, db)
            if r["state"] == "saved"
        ],
    )

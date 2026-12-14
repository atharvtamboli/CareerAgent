"""Separate sign-in and Gmail grants. No provider tokens in cookies or backups."""

import base64
import hashlib
import os
import secrets
import time
from threading import Lock
from typing import Literal
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from pydantic import Field
from pilot.gmail_integration import fetch, SCOPE
from pilot.integrations import parse_import
from api.workspace import (
    Input,
    database,
    owner,
    digest,
    session_cookie,
    session_digest,
    throttle,
    issue_session,
)

router = APIRouter(prefix="/api/v1/connections")
lock = Lock()
flows = {}
grants = {}


def cleanup():
    for store in (flows, grants):
        for key, entry in list(store.items()):
            if entry[0] <= time.monotonic():
                store.pop(key, None)


def sid(request):
    return session_digest(request)


def configuration(kind):
    prefix = "GOOGLE_LOGIN" if kind == "google" else "GMAIL"
    client = os.getenv(prefix + "_CLIENT_ID")
    secret = os.getenv(prefix + "_CLIENT_SECRET")
    callback = os.getenv("CAREER_" + prefix + "_CALLBACK", "")
    if (
        not client
        or not secret
        or not callback.startswith("https://")
        and not (
            os.getenv("CAREER_ENV") != "production"
            and callback.startswith("http://127.0.0.1:")
        )
    ):
        raise HTTPException(503, "Provider unavailable")
    return client, secret, callback


class Approval(Input):
    consent: Literal[True]


@router.post("/{kind}/start")
def start(
    kind: Literal["google", "gmail"],
    body: Approval,
    request: Request,
    response: Response,
    db=Depends(database),
):
    client, _, callback = configuration(kind)
    signed_in = kind == "gmail" or request.cookies.get(session_cookie())
    uid = owner(request, db) if signed_in else None
    throttle(request, "oauth", str(uid) if uid else "", uid is None)
    state = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    with lock:
        cleanup()
        if len(flows) >= 1000:
            raise HTTPException(429)
        flows[state] = (
            time.monotonic() + 600,
            kind,
            digest(browser),
            sid(request),
            uid,
            verifier,
        )
    response.set_cookie(
        "oauth_flow",
        browser,
        httponly=True,
        secure=os.getenv("CAREER_ENV") == "production",
        samesite="lax",
        max_age=600,
    )
    return {
        "url": "https://accounts.google.com/o/oauth2/v2/auth?"
        + urlencode(
            dict(
                client_id=client,
                redirect_uri=callback,
                response_type="code",
                scope=SCOPE if kind == "gmail" else "openid email",
                prompt="select_account",
                state=state,
                code_challenge=challenge,
                code_challenge_method="S256",
            )
        )
    }


@router.get("/{kind}/callback")
def callback(
    kind: Literal["google", "gmail"],
    request: Request,
    response: Response,
    state: str = Query(max_length=128),
    code: str = Query(max_length=4096),
    db=Depends(database),
):
    with lock:
        cleanup()
        flow = flows.pop(state, None)
    if not flow or flow[1:4] != (
        kind,
        digest(request.cookies.get("oauth_flow", "")),
        sid(request),
    ):
        raise HTTPException(400, "Invalid or expired authorization")
    uid, verifier = flow[4:]
    if uid is not None and owner(request, db) != uid:
        raise HTTPException(403)
    client, secret, redirect = configuration(kind)
    response.delete_cookie("oauth_flow")
    try:
        answer = fetch(
            "https://oauth2.googleapis.com/token",
            dict(
                client_id=client,
                client_secret=secret,
                code=code,
                redirect_uri=redirect,
                grant_type="authorization_code",
                code_verifier=verifier,
            ),
        )
        token = answer["access_token"]
        if kind == "gmail":
            if not uid or SCOPE not in answer.get("scope", "").split():
                raise HTTPException(403)
            with lock:
                grants[sid(request)] = (
                    time.monotonic() + min(1800, int(answer["expires_in"])),
                    uid,
                    token,
                )
            return {"connected": True}
        identity = fetch(
            "https://openidconnect.googleapis.com/v1/userinfo", token=token
        )
        sub = identity["sub"]
        email = identity["email"].strip().casefold()
        if not sub or not email or identity.get("email_verified") is not True:
            raise HTTPException(403)
    except (ValueError, OSError, KeyError, TypeError):
        raise HTTPException(502, "Provider error")
    linked = db.execute(
        "SELECT owner FROM google_identities WHERE subject=%s", (sub,)
    ).fetchone()
    if uid is not None:
        if not db.execute(
            "SELECT id FROM accounts WHERE id=%s AND email=%s", (uid, email)
        ).fetchone():
            raise HTTPException(403)
        if not linked:
            db.execute(
                "INSERT INTO google_identities VALUES(%s,%s) ON CONFLICT DO NOTHING",
                (sub, uid),
            )
            linked = db.execute(
                "SELECT owner FROM google_identities WHERE subject=%s", (sub,)
            ).fetchone()
        if not linked or linked["owner"] != uid:
            raise HTTPException(409)
    if not linked:
        raise HTTPException(403, "Sign in with a password and link Google first")
    issue_session(request, response, db, linked["owner"])
    return {"connected": True}


def grant(request, uid):
    with lock:
        cleanup()
        entry = grants.get(sid(request))
    if not entry or entry[1] != uid:
        raise HTTPException(403)
    return entry[2]


class Search(Approval):
    query: str = Field(min_length=1, max_length=200)


ROOT = "https://gmail.googleapis.com/gmail/v1/users/me/messages"


@router.post("/gmail/search")
def search(body: Search, request: Request, uid=Depends(owner)):
    token = grant(request, uid)
    throttle(request, "mail", str(uid), False)
    try:
        rows = fetch(
            ROOT + "?" + urlencode(dict(q=body.query, maxResults=10)), token=token
        )
        return [r["id"] for r in rows.get("messages", [])[:10]]
    except (OSError, KeyError, ValueError):
        raise HTTPException(502, "Mail search failed")


class Selection(Approval):
    message_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,128}$")
    company: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=9, max_length=2048)


@router.post("/gmail/preview")
def preview(body: Selection, request: Request, uid=Depends(owner)):
    token = grant(request, uid)
    throttle(request, "mail", str(uid), False)
    try:
        raw = fetch(ROOT + "/" + body.message_id + "?format=raw", token=token)["raw"]
        return parse_import(
            "email", base64.urlsafe_b64decode(raw + "==="), body.model_dump()
        )[0]
    except (OSError, KeyError, ValueError, TypeError):
        raise HTTPException(422, "Cannot preview this message")


@router.delete("/gmail")
def disconnect(request: Request, uid=Depends(owner)):
    with lock:
        grants.pop(sid(request), None)
    return {"connected": False}

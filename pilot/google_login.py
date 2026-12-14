"""Optional Google sign-in. Mail access requires a separate consent flow."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import abort, g, redirect, request, session, url_for
from werkzeug.security import generate_password_hash


def register_google(app):
    client = os.environ.get("GOOGLE_LOGIN_CLIENT_ID")
    secret = os.environ.get("GOOGLE_LOGIN_CLIENT_SECRET")
    callback = os.environ.get("GOOGLE_LOGIN_CALLBACK")
    enabled = bool(client and secret and callback)
    if enabled and os.environ.get("CAREER_ENV") == "production" and not callback.startswith("https://"):
        raise RuntimeError("Google login requires an HTTPS production callback")
    app.config["GOOGLE_LOGIN_ENABLED"] = enabled

    @app.post("/auth/google")
    def google_start():
        if not enabled:
            abort(503)
        verifier = secrets.token_urlsafe(48)
        state = secrets.token_urlsafe(32)
        session["login_flow"] = [state, verifier, time.time(), session.get("owner")]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(dict(
            client_id=client,redirect_uri=callback,response_type="code",scope="openid email",
            state=state,code_challenge=challenge,code_challenge_method="S256",prompt="select_account")))

    @app.get("/auth/google/callback")
    def google_callback():
        flow = session.pop("login_flow", None)
        if not enabled or not flow or time.time()-flow[2]>600 or flow[3]!=session.get("owner"):
            abort(400)
        if not hmac.compare_digest(flow[0].encode(),request.args.get("state","").encode()):
            abort(400)
        try:
            body = urlencode(dict(client_id=client,client_secret=secret,code=request.args["code"],
                redirect_uri=callback,grant_type="authorization_code",code_verifier=flow[1])).encode()
            with urlopen(Request("https://oauth2.googleapis.com/token", data=body),timeout=8) as response:
                token=json.load(response)["access_token"]
            with urlopen(Request("https://openidconnect.googleapis.com/v1/userinfo",
                    headers={"Authorization":"Bearer "+token}),timeout=8) as response:
                identity=json.load(response)
            sub=identity["sub"]
            email=identity["email"].strip().casefold()
            if identity.get("email_verified") is not True or not sub or not email:
                abort(403)
        except (KeyError, ValueError, OSError):
            abort(400,"Google sign-in could not be completed.")
        with g.db:
            g.db.execute("BEGIN IMMEDIATE")
            row=g.db.execute("SELECT owner FROM google_identities WHERE subject=?",(sub,)).fetchone()
            owner=session.get("owner")
            if row:
                if owner and owner!=row[0]:
                    abort(409)
                owner=row[0]
            else:
                existing=g.db.execute("SELECT id FROM accounts WHERE email=?",(email,)).fetchone()
                if existing and existing[0]!=owner:
                    abort(409,"Sign in to your existing account first to link Google.")
                if owner and (not existing or existing[0]!=owner):
                    abort(409,"Choose the Google account matching your account email.")
                if not owner:
                    owner=secrets.randbelow(2**52)+1
                    if g.db.execute("SELECT 1 FROM deleted_accounts WHERE id=?",(owner,)).fetchone():
                        abort(409)
                    g.db.execute("INSERT INTO accounts VALUES(?,?,?)",(owner,email,generate_password_hash(secrets.token_urlsafe(48))))
                    g.db.execute("INSERT INTO profiles(owner,fields) VALUES(?,?)",(owner,"{}"))
                if g.db.execute("SELECT 1 FROM google_identities WHERE owner=?",(owner,)).fetchone():
                    abort(409)
                g.db.execute("INSERT INTO google_identities VALUES(?,?)",(sub,owner))
        session.clear()
        session["owner"]=owner
        session["google_reauth"]=time.time()
        return redirect(url_for("privacy_page" if flow[3] else "home"))

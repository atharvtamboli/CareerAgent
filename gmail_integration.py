"""Interactive Gmail import with optional encrypted reconnection."""
import base64
import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from flask import abort, g, redirect, render_template, request, session, url_for
from cryptography.fernet import Fernet, InvalidToken
from integrations import PREVIEW_LIFETIME, parse_import

SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
REDIRECT = 'http://127.0.0.1:5050/gmail/callback'
TOKENS = {}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def configured():
    return bool(os.getenv('GMAIL_CLIENT_ID') and os.getenv('GMAIL_CLIENT_SECRET'))


def disconnect(*, forget=True):
    owner = session.get('owner')
    if forget and owner:
        g.db.execute('DELETE FROM gmail_connections WHERE owner=?', (owner,))
        g.db.execute('DELETE FROM gmail_pending WHERE owner=?', (owner,))
        for key, item in TOKENS.copy().items():
            if item[0] == owner:
                TOKENS.pop(key, None)
    TOKENS.pop(session.pop('gmail_connection',None),None)
    session.pop('gmail_state',None)
    session.pop('gmail_verifier',None)
    session.pop('gmail_flow',None)


def token_for():
    now=time.time()
    for key,item in list(TOKENS.items()):
        if item[2]<=now:
            TOKENS.pop(key,None)
    item=TOKENS.get(session.get('gmail_connection'))
    return item[1] if item and item[0]==session.get('owner') else None


def fetch(url, data=None, token=None, limit=4_000_000):
    headers={'Accept':'application/json'}
    if token:
        headers['Authorization']='Bearer '+token
    if data is not None:
        headers['Content-Type']='application/x-www-form-urlencoded'
    with build_opener(NoRedirect()).open(Request(url,data=urlencode(data).encode() if data is not None else None,headers=headers),timeout=12) as response:
        raw=response.read(limit+1)
    if len(raw)>limit:
        raise ValueError('Gmail response is too large.')
    return json.loads(raw)


def register_gmail(app, dbpath):
    key = os.environ.get('CAREER_GMAIL_TOKEN_KEY')
    cipher = Fernet(key.encode('ascii')) if key else None
    callback = os.environ.get('GMAIL_CALLBACK', REDIRECT)
    if configured() and os.environ.get('CAREER_ENV') == 'production' and not callback.startswith('https://'):
        raise RuntimeError('Gmail requires an HTTPS production callback')
    with closing(sqlite3.connect(dbpath)) as db:
        db.executescript("""CREATE TABLE IF NOT EXISTS gmail_connections(
            owner INTEGER PRIMARY KEY, sealed_refresh BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS gmail_pending(
            owner INTEGER PRIMARY KEY, state_digest TEXT NOT NULL, expires REAL NOT NULL);""")

    def consent():
        if not session.get('owner') or not g.db.execute('SELECT 1 FROM import_consent WHERE owner=?',(session['owner'],)).fetchone():
            abort(403)

    def stored_connection():
        if not cipher or not configured():
            return None
        return g.db.execute('SELECT sealed_refresh FROM gmail_connections WHERE owner=?',
                            (session['owner'],)).fetchone()

    def refresh_token(connection):
        owner = session['owner']
        sealed = connection[0]
        try:
            prefix = f'{owner}:'.encode()
            decrypted = cipher.decrypt(sealed)
            if not decrypted.startswith(prefix):
                raise InvalidToken
            data = fetch('https://oauth2.googleapis.com/token', {
                'client_id': os.environ['GMAIL_CLIENT_ID'],
                'client_secret': os.environ['GMAIL_CLIENT_SECRET'],
                'refresh_token': decrypted[len(prefix):].decode(),
                'grant_type': 'refresh_token',
            })
        except (HTTPError, InvalidToken) as exc:
            invalid = isinstance(exc, InvalidToken)
            if isinstance(exc, HTTPError):
                with exc:
                    if exc.code == 400:
                        try:
                            invalid = json.loads(exc.read(4096)).get('error') == 'invalid_grant'
                        except (ValueError, AttributeError):
                            pass
            if invalid:
                with g.db:
                    g.db.execute('DELETE FROM gmail_connections WHERE owner=? AND sealed_refresh=?',
                                 (owner, sealed))
            raise ValueError('Gmail reconnection failed') from exc
        current = stored_connection()
        if not current or current[0] != sealed:
            raise ValueError('Gmail connection changed')
        return data['access_token']

    @app.route('/gmail',methods=['GET','POST'])
    def gmail():
        consent()
        token=token_for()
        connection=stored_connection()
        rows=[]
        error=''
        if request.method=='POST':
            action=request.form.get('action')
            if action=='connect' and configured():
                persistent = bool(cipher and request.form.get('remember') == 'yes')
                state = secrets.token_urlsafe(32)
                now = time.time()
                with g.db:
                    disconnect()
                    g.db.execute('DELETE FROM gmail_pending WHERE expires <= ?', (now,))
                    if persistent:
                        g.db.execute("INSERT INTO gmail_pending VALUES(?,?,?)",
                                     (session['owner'], hashlib.sha256(state.encode()).hexdigest(), now + 600))
                session['gmail_state']=state
                verifier=secrets.token_urlsafe(64)
                session['gmail_verifier']=verifier
                session['gmail_flow'] = [time.time(), session['owner'], persistent]
                challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
                params = dict(client_id=os.environ['GMAIL_CLIENT_ID'], redirect_uri=callback,
                              response_type='code', scope=SCOPE, state=session['gmail_state'],
                              access_type='offline' if persistent else 'online',
                              code_challenge=challenge, code_challenge_method='S256')
                if persistent:
                    params['prompt'] = 'consent'
                return redirect('https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params))
            if action=='disconnect':
                with g.db:
                    disconnect()
                return redirect(url_for('gmail'))
            if not token and not connection:
                abort(403)
            try:
                if not token:
                    token = refresh_token(connection)
                root='https://gmail.googleapis.com/gmail/v1/users/me/messages'
                if action=='search':
                    query=request.form.get('query','').strip()[:200]
                    if not query:
                        raise ValueError('Enter a placement-related search.')
                    found=fetch(root+'?'+urlencode({'q':query,'maxResults':10}),token=token)
                    for item in found.get('messages',[])[:10]:
                        ident=item['id']
                        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',ident):
                            continue
                        meta=fetch(root+'/'+ident+'?format=metadata&metadataHeaders=Subject',token=token)
                        subject=next((h['value'] for h in meta.get('payload',{}).get('headers',[]) if h['name'].lower()=='subject'),'No subject')
                        rows.append({'id':ident,'subject':subject[:300]})
                elif action=='preview':
                    ident=request.form.get('message_id','')
                    if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',ident):
                        abort(400)
                    data=fetch(root+'/'+ident+'?format=raw',token=token)
                    encoded=data['raw']
                    raw=base64.urlsafe_b64decode(encoded+'='*(-len(encoded)%4))
                    if len(raw)>2_000_000:
                        raise ValueError('Email exceeds the import limit.')
                    records=parse_import('email',raw,request.form)
                    with g.db:
                        owner = session['owner']
                        saved = g.db.execute("""INSERT OR REPLACE INTO import_preview
                            SELECT ?,?,?,? WHERE EXISTS (SELECT 1 FROM import_consent WHERE owner=?)
                              AND (? IS NULL OR EXISTS (SELECT 1 FROM gmail_connections
                                   WHERE owner=? AND sealed_refresh=?))""",
                            (owner, 'gmail', json.dumps(records), time.time() + PREVIEW_LIFETIME, owner,
                             connection[0] if connection else None, owner,
                             connection[0] if connection else None))
                        if not saved.rowcount:
                            abort(403)
                    return redirect(url_for('integrations'),code=303)
                else:
                    abort(400)
            except (OSError,ValueError,KeyError):
                error='Gmail request or import failed. Check consent, message format and company.'
        return render_template('gmail.html',configured=configured(),connected=bool(token or stored_connection()),
                               can_remember=bool(cipher),rows=rows,error=error)

    @app.get('/gmail/callback')
    def gmail_callback():
        consent()
        state=session.pop('gmail_state','')
        verifier=session.pop('gmail_verifier','')
        flow=session.pop('gmail_flow',None)
        if (not configured() or not state or not verifier or not flow
                or flow[1] != session['owner'] or not 0 <= time.time() - flow[0] <= 600
                or not secrets.compare_digest(state.encode(),request.args.get('state','').encode())
                or not request.args.get('code')):
            abort(400,'Gmail authorization was cancelled or expired.')
        try:
            data=fetch('https://oauth2.googleapis.com/token',dict(client_id=os.environ['GMAIL_CLIENT_ID'],client_secret=os.environ['GMAIL_CLIENT_SECRET'],redirect_uri=callback,code=request.args['code'],code_verifier=verifier,grant_type='authorization_code'))
            if SCOPE not in data.get('scope','').split():
                abort(403)
            if flow[2]:
                if not cipher or not data.get('refresh_token'):
                    raise ValueError('Refresh token unavailable')
                owner = session['owner']
                sealed = cipher.encrypt(f"{owner}:{data['refresh_token']}".encode())
                with g.db:
                    pending = g.db.execute("""DELETE FROM gmail_pending
                        WHERE owner=? AND state_digest=? AND expires>?""",
                        (owner, hashlib.sha256(state.encode()).hexdigest(), time.time()))
                    if not pending.rowcount:
                        abort(400, 'Gmail connection was cancelled or expired.')
                    saved = g.db.execute("""INSERT OR REPLACE INTO gmail_connections
                        SELECT ?,? WHERE EXISTS (SELECT 1 FROM import_consent WHERE owner=?)
                        AND EXISTS (SELECT 1 FROM accounts WHERE id=?)""", (owner, sealed, owner, owner))
                    if not saved.rowcount:
                        abort(403)
            else:
                key=secrets.token_urlsafe(32)
                TOKENS[key]=(session['owner'],data['access_token'],time.time()+min(int(data['expires_in']),3600))
                session['gmail_connection']=key
        except (OSError,ValueError,KeyError):
            abort(400,'Gmail authorization failed.')
        return redirect(url_for('gmail'))

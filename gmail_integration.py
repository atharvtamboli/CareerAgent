"""Interactive local Gmail import. Tokens expire in memory; no mailbox polling."""
import base64
import hashlib
import json
import os
import re
import secrets
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from flask import abort, g, redirect, render_template, request, session, url_for
from integrations import parse_import

SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
REDIRECT = os.environ.get('GMAIL_REDIRECT') or 'http://127.0.0.1:5050/gmail/callback'

TOKENS = {}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def configured():
    return bool(os.getenv('GMAIL_CLIENT_ID') and os.getenv('GMAIL_CLIENT_SECRET'))


def disconnect():
    TOKENS.pop(session.pop('gmail_connection',None),None)
    session.pop('gmail_state',None)
    session.pop('gmail_verifier',None)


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


def register_gmail(app):
    if configured() and os.environ.get('CAREER_ENV') == 'production' and not REDIRECT.startswith('https://'):
        raise RuntimeError('Set GMAIL_REDIRECT to the HTTPS callback registered with Google')

    def consent():

        if not session.get('owner') or not g.db.execute('SELECT 1 FROM import_consent WHERE owner=?',(session['owner'],)).fetchone():
            abort(403)

    @app.route('/gmail',methods=['GET','POST'])
    def gmail():
        consent()
        token=token_for()
        rows=[]
        error=''
        if request.method=='POST':
            action=request.form.get('action')
            if action=='connect' and configured():
                disconnect()
                session['gmail_state']=secrets.token_urlsafe(32)
                verifier=secrets.token_urlsafe(64)
                session['gmail_verifier']=verifier
                challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
                return redirect('https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=os.environ['GMAIL_CLIENT_ID'],redirect_uri=REDIRECT,response_type='code',scope=SCOPE,state=session['gmail_state'],access_type='online',code_challenge=challenge,code_challenge_method='S256')))
            if action=='disconnect':
                disconnect()
                return redirect(url_for('gmail'))
            if not token:
                abort(403)
            try:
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
                        g.db.execute('INSERT OR REPLACE INTO import_preview VALUES(?,?,?)',(session['owner'],'gmail',json.dumps(records)))
                    return redirect(url_for('integrations'),code=303)
                else:
                    abort(400)
            except (OSError,ValueError,KeyError):
                error='Gmail request or import failed. Check consent, message format and company.'
        return render_template('gmail.html',configured=configured(),connected=bool(token),rows=rows,error=error)

    @app.get('/gmail/callback')
    def gmail_callback():
        consent()
        state=session.pop('gmail_state','')
        verifier=session.pop('gmail_verifier','')
        if not configured() or not state or not verifier or not secrets.compare_digest(state,request.args.get('state','')) or not request.args.get('code'):
            abort(400,'Gmail authorization was cancelled or expired.')
        try:
            data=fetch('https://oauth2.googleapis.com/token',dict(client_id=os.environ['GMAIL_CLIENT_ID'],client_secret=os.environ['GMAIL_CLIENT_SECRET'],redirect_uri=REDIRECT,code=request.args['code'],code_verifier=verifier,grant_type='authorization_code'))
            if SCOPE not in data.get('scope','').split():
                abort(403)
            key=secrets.token_urlsafe(32)
            TOKENS[key]=(session['owner'],data['access_token'],time.time()+min(int(data['expires_in']),3600))
            session['gmail_connection']=key
        except (OSError,ValueError,KeyError):
            abort(400,'Gmail authorization failed.')
        return redirect(url_for('gmail'))

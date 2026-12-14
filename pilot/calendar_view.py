"""Owner-scoped calendar for confirmed personal dates; no external sync."""
from datetime import date, timedelta
import json
from flask import abort, Response, g, redirect, render_template, session, url_for


def calendar_events(db, owner):
    events = []
    for identifier,title,due in db.execute("SELECT a.id,a.title,f.due FROM applications a JOIN application_followups f ON f.application=a.id WHERE a.owner=? AND f.due<>'' AND a.status NOT IN ('Rejected','Withdrawn')",(owner,)):
        events.append((f'application-{identifier}',due,'Application follow-up: '+title,url_for('application',identifier=identifier)))
    for company,job_id,due in db.execute('SELECT company,job_id,due FROM job_reminders WHERE owner=?',(owner,)):
        events.append((f'reminder-{company}-{job_id}',due,'Job reminder: '+company,url_for('job_detail',company=company,job_id=job_id)))
    for fingerprint,raw in db.execute('SELECT fingerprint,data FROM private_opportunities WHERE owner=?',(owner,)):
        item = json.loads(raw)
        if item['deadline']:
            events.append(('notice-'+fingerprint,item['deadline'],'Imported deadline: '+item['title'],url_for('integrations')))
    for identifier,skill,due,company,job_id,plan in db.execute('SELECT t.id,t.skill,t.due,p.company,p.job_id,p.id FROM learning_tasks t JOIN learning_plans p ON p.id=t.plan WHERE p.owner=? AND t.completed=0',(owner,)):
        events.append((f'learning-{identifier}',due,'Practice: '+skill,url_for('coach',company=company,job_id=job_id,plan=plan)))
    return sorted(events,key=lambda event:event[1])


def register_calendar(app):
    @app.get("/api/v1/me/calendar")
    def calendar_list():
        owner = session.get("owner")
        if not owner:
            abort(401)
        events = calendar_events(g.db, owner)
        return dict(items=[dict(id=key,date=due,title=title,detail=link) for key,due,title,link in events])

    @app.get('/calendar')
    def calendar_page():
        if not session.get('owner'):
            return redirect(url_for('account'))
        return render_template('calendar.html',events=calendar_events(g.db,session['owner']))

    @app.get('/calendar.ics')
    def calendar_export():
        if not session.get('owner'):
            return redirect(url_for('account'))
        from hashlib import sha256
        from datetime import datetime,timezone
        def escape(text):
            return text.replace('\\','\\\\').replace('\r','').replace('\n','\\n').replace(';','\\;').replace(',','\\,')
        lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Career Agent//Personal calendar//EN']
        for identifier,due,title,_ in calendar_events(g.db,session['owner']):
            try:
                day=date.fromisoformat(due)
            except ValueError:
                continue
            uid=sha256(f"{session['owner']}:{identifier}".encode()).hexdigest()
            lines.extend(['BEGIN:VEVENT',f'UID:{uid}@career-agent.local','DTSTAMP:'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),'DTSTART;VALUE=DATE:'+day.strftime('%Y%m%d'),'DTEND;VALUE=DATE:'+(day+timedelta(days=1)).strftime('%Y%m%d'),'SUMMARY:'+escape(title),'END:VEVENT'])
        lines.append('END:VCALENDAR')
        return Response('\r\n'.join(lines)+'\r\n',mimetype='text/calendar',headers={'Content-Disposition':'attachment; filename="career-calendar.ics"'})

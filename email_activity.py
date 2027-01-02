"""Private outreach reports and anonymous, single-message links for event ads."""
from base64 import b64decode
from datetime import datetime, timezone
import re
from secrets import token_urlsafe
from time import time

from flask import Response, abort, redirect, render_template, request, session, url_for
import psycopg
import sqlite3

ORIGIN = 'https://hotdogfighting.com'
EVENT = re.compile(r'/regional/events/[a-z0-9][a-z0-9-]{0,199}')
PIXEL = b64decode('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7')


def register_email_activity(app, owner_signed_in):
    def private_response(response):
        response.headers['Cache-Control'] = 'private, no-store, max-age=0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @app.route('/interview-desk/email-activity', methods=['GET', 'POST'])
    def email_activity():
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        if session.get('desk_staff'):
            abort(403)
        store = app.extensions.get('nationwide')
        if not store:
            abort(503, 'Email activity needs persistent Regional storage.')
        batch = request.args.get('batch', '')
        if request.method == 'POST':
            path = request.form.get('event', '').strip().removeprefix(ORIGIN).rstrip('/')
            names = [line.strip() for line in request.form.get('labels', '').splitlines() if line.strip()]
            title = request.form.get('title', '').strip()
            if (not EVENT.fullmatch(path) or not 1 <= len(title) <= 100 or
                    not 1 <= len(names) <= 100 or any(len(n) > 120 for n in names)
                    or len({n.casefold() for n in names}) != len(names)):
                abort(400, 'Use a public event URL, a batch name and 1–100 different business labels.')
            batch = token_urlsafe(16)
            created = int(time())
            with store.transaction(write=True) as db:
                db("""CREATE TABLE IF NOT EXISTS outreach_mail_batches (
                      batch TEXT PRIMARY KEY, title TEXT NOT NULL, path TEXT NOT NULL, created BIGINT NOT NULL)""")
                db("""CREATE TABLE IF NOT EXISTS outreach_mail_links (
                      batch TEXT NOT NULL REFERENCES outreach_mail_batches(batch) ON DELETE CASCADE,
                      label TEXT NOT NULL, image_key TEXT UNIQUE NOT NULL, link_key TEXT UNIQUE NOT NULL,
                      loaded BIGINT, clicked BIGINT, PRIMARY KEY(batch, label))""")
                db('INSERT INTO outreach_mail_batches VALUES (?,?,?,?)', (batch, title, path, created))
                for name in names:
                    db('INSERT INTO outreach_mail_links (batch,label,image_key,link_key) VALUES (?,?,?,?)',
                       (batch, name, token_urlsafe(24), token_urlsafe(24)))
            return redirect(url_for('email_activity', batch=batch), 303)

        with store.transaction() as db:
            exists = (db("SELECT 1 FROM sqlite_master WHERE name='outreach_mail_batches'").fetchone()
                      if store.sqlite else db("SELECT to_regclass('outreach_mail_batches')").fetchone()[0])
            batches = db('SELECT batch,title,path,created FROM outreach_mail_batches ORDER BY created DESC').fetchall() if exists else []
            selected = next((row for row in batches if row[0] == batch), None)
            if batch and not selected:
                abort(404)
            rows = db('SELECT label,image_key,link_key,loaded,clicked FROM outreach_mail_links WHERE batch=? ORDER BY label',
                      (batch,)).fetchall() if selected else []

        def stamp(ts):
            return datetime.fromtimestamp(ts, timezone.utc).strftime('%Y-%m-%d %H:%M UTC') if ts else '—'

        report = [dict(label=name, loaded=stamp(loaded), clicked=stamp(clicked),
                       pixel=ORIGIN + url_for('mail_image', key=image),
                       link=ORIGIN + url_for('mail_event', key=link, slug=selected[2].split('/')[-1]))
                  for name, image, link, loaded, clicked in rows]
        return render_template('local_desk.html', view='analytics', email_report=report,
                               batches=batches, selected=selected, stamp=stamp, origin=ORIGIN)

    def record(key, slug=None):
        store = app.extensions.get('nationwide')
        if not store or request.method != 'GET' or not re.fullmatch('[A-Za-z0-9_-]{32}', key):
            return
        if any('prefetch' in request.headers.get(h, '').lower() for h in ('Purpose', 'Sec-Purpose')):
            return
        try:
            with store.transaction(write=True) as db:
                if slug is None:
                    db('UPDATE outreach_mail_links SET loaded=? WHERE image_key=? AND loaded IS NULL',
                       (int(time()), key))
                else:
                    db("""UPDATE outreach_mail_links SET clicked=? WHERE link_key=? AND clicked IS NULL
                          AND batch IN (SELECT batch FROM outreach_mail_batches WHERE path=?)""",
                       (int(time()), key, '/regional/events/' + slug))
        except (psycopg.Error, sqlite3.Error):
            app.logger.warning('Email activity storage unavailable')

    @app.get('/mail/view/<key>.gif')
    def mail_image(key):
        record(key)
        return private_response(Response(PIXEL, mimetype='image/gif'))

    @app.get('/mail/event/<key>/<slug>')
    def mail_event(key, slug):
        path = '/regional/events/' + slug
        if not EVENT.fullmatch(path):
            abort(404)
        record(key, slug)
        return private_response(redirect(path + '?utm_source=hotdogfighting&utm_medium=email&utm_campaign=event_ads'))

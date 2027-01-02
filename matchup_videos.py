"""An editor can release one approved YouTube interview per fighter and matchup."""

from contextlib import closing, contextmanager
import re
import sqlite3
from urllib.parse import parse_qs, urlsplit

import psycopg
from flask import abort, current_app, flash, redirect, render_template, request, url_for

from amateur_coverage import event_bout_lineup
from amateur_events import cached_amateur_lineup, regional_event
from event_matchups import card_rows, confirmed
from ufc_events import cached_events


def youtube_id(link):
    try:
        url = urlsplit(link.strip())
    except ValueError:
        return None
    if url.scheme != 'https':
        return None
    host = url.netloc.lower()
    path = url.path.rstrip('/')
    if host == 'youtu.be':
        value = path.removeprefix('/')
    elif host in {'www.youtube.com', 'youtube.com', 'm.youtube.com', 'www.youtube-nocookie.com'}:
        if path == '/watch':
            value = parse_qs(url.query).get('v', [''])[0]
        elif path.startswith(('/shorts/', '/live/', '/embed/')):
            value = path.split('/', 2)[-1]
        else:
            return None
    else:
        return None
    return value if re.fullmatch(r'[a-zA-Z0-9_-]{11}', value) else None


class MatchupVideos:
    def __init__(self, filename, database_url=''):
        self.filename, self.database_url = filename, database_url
        self.ready = False

    @contextmanager
    def transaction(self):
        with (psycopg.connect(self.database_url, connect_timeout=5) if self.database_url
              else closing(sqlite3.connect(self.filename, timeout=5))) as conn:
            def execute(sql, params=()):
                return conn.execute(sql.replace('?', '%s') if self.database_url else sql, params)
            if not self.ready:
                if self.database_url:
                    execute('SELECT pg_advisory_xact_lock(hashtext(\'hf-interview-videos\'))')
                execute('''CREATE TABLE IF NOT EXISTS matchup_interviews (
                    event_path TEXT NOT NULL, pair_key TEXT NOT NULL, fighter_id TEXT NOT NULL,
                    fighter TEXT NOT NULL, title TEXT NOT NULL, video_id TEXT NOT NULL,
                    PRIMARY KEY(event_path, pair_key, fighter_id))''')
                conn.commit()
                self.ready = True
            yield execute
            conn.commit()

    def list(self, path):
        with self.transaction() as db:
            rows = db('''SELECT pair_key,fighter_id,fighter,title,video_id
                         FROM matchup_interviews WHERE event_path=? ORDER BY fighter''', (path,))
            return [dict(zip(('pair_key','fighter_id','fighter','title','video_id'), row)) for row in rows]

    def regional_interviews(self, state):
        """Only surface approved videos still attached to a public matchup in this state."""
        prefix = url_for('amateur_event_page', slug='').rstrip('/') + '/'
        try:
            with self.transaction() as db:
                rows = db('''SELECT event_path,pair_key,fighter_id,fighter,title FROM matchup_interviews
                             WHERE event_path LIKE ? ORDER BY event_path,fighter''',
                          (prefix + '%',)).fetchall()
        except (sqlite3.Error, psycopg.Error) as exc:
            current_app.logger.warning('State interview videos unavailable (%s)', type(exc).__name__)
            return []
        filename = current_app.config['DB_FILE']
        pairs = {}
        videos = []
        for path, key, fighter_id, fighter, title in rows:
            slug = path.removeprefix(prefix)
            if slug not in pairs:
                # Published videos can outlive their event's calendar listing.
                event = regional_event(filename, slug)
                pairs[slug] = {}
                if event and event['calendar_visible'] and event['state'] == state:
                    lineup = event_bout_lineup(event, cached_amateur_lineup(filename, slug))
                    pairs[slug] = {p.key: (p.red_id, p.blue_id) for _, p in confirmed(card_rows(event, lineup))}
            if fighter_id in pairs[slug].get(key, ()):
                videos.append(dict(event_slug=slug, story_slug=key, title=title, guest=fighter, kind='Video interview',
                                   interview=True, video=True, published_on=None,
                                   path=url_for('amateur_event_page', slug=slug, matchup=key, _anchor='matchup')))
        return videos

    def put(self, path, pair, person, fighter, title, video_id):
        with self.transaction() as db:
            db('''INSERT INTO matchup_interviews (event_path,pair_key,fighter_id,fighter,title,video_id)
                  VALUES (?,?,?,?,?,?) ON CONFLICT(event_path,pair_key,fighter_id) DO UPDATE SET
                  video_id=excluded.video_id,title=excluded.title,fighter=excluded.fighter''',
               (path, pair, person, fighter, title, video_id))

    def remove(self, path, pair, person, video_id):
        with self.transaction() as db:
            return db('''DELETE FROM matchup_interviews
                         WHERE event_path=? AND pair_key=? AND fighter_id=? AND video_id=?''',
                      (path, pair, person, video_id)).rowcount


def ufc_lineup(event):
    return [dict(red=b['red']['name'], blue=b['blue']['name'], details=b.get('weight_class'),
                 anchor=f'ufc-{i}') for i,b in enumerate(event.get('bouts') or [])]


def register_video_desk(app, require_owner):
    @app.route('/interview-desk/<slug>/videos', methods=['GET','POST'])
    @app.route('/interview-desk/ufc/<slug>/videos', methods=['GET','POST'], endpoint='desk_ufc_videos')
    def desk_videos(slug):
        require_owner()
        ufc = request.endpoint == 'desk_ufc_videos'
        db = app.config['DB_FILE']
        if ufc:
            event = next((e for e in cached_events(db)['events'] if e['slug'] == slug), None) or abort(404)
            lineup = ufc_lineup(event)
        else:
            event = regional_event(db, slug) or abort(404)
            lineup = event_bout_lineup(event, cached_amateur_lineup(db, slug))
        path = url_for('event_page' if ufc else 'amateur_event_page', slug=slug)
        store = current_app.extensions['matchup_videos']
        options = {}
        for row, pair in confirmed(card_rows(event, lineup)):
            for side, other, person in [('red','blue',pair.red_id),('blue','red',pair.blue_id)]:
                options[pair.key + '.' + person] = (row[side],row[other])
        error = None
        if request.method == 'POST':
            slot = request.form.get('slot','')
            if request.form.get('action') == 'remove':
                pair, _, person = slot.partition('.')
                if not store.remove(path, pair, person, request.form.get('id','')):
                    abort(409)
                flash('Interview removed from this event.')
                return redirect(request.path, code=303)
            if slot not in options:
                abort(409, 'This matchup changed. Refresh the card before publishing.')
            pair, person = slot.split('.')
            title = request.form.get('title','').strip()
            clip = youtube_id(request.form.get('url',''))
            if not clip or not 1 <= len(title) <= 140:
                error = 'Enter a valid HTTPS YouTube video link and a headline up to 140 characters.'
            elif request.form.get('approved') != 'yes':
                error = 'Confirm that the guest has approved publication.'
            else:
                store.put(path, pair, person, options[slot][0], title, clip)
                flash('Video saved for this matchup.')
                return redirect(request.path, code=303)
        return render_template('local_desk.html', view='videos', slug=slug, event=event, path=path,
                               options=options, clips=store.list(path), error=error), 400 if error else 200

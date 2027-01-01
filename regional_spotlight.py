"""Editorial selection for the Fight Map."""

import json
import sqlite3
from hashlib import sha256

from flask import abort, flash, redirect, render_template, request, url_for
from psycopg import Error as PostgresError

from amateur_events import regional_event
from nationwide_store import NationwideStore
from regional_editorial import publication_time, published_catalog, without_sources
from regional_features import state_feature_stories


def selection_token(selection):
    return sha256(json.dumps(selection).encode()).hexdigest()


class Spotlight:
    def __init__(self, app, database_url):
        self.app = app
        self.db_file = app.config['DB_FILE']
        self.storage = NationwideStore(database_url or self.db_file, sqlite=not database_url)
        with self.storage.transaction(write=True) as db:
            db("""CREATE TABLE IF NOT EXISTS regional_spotlight (
                id INTEGER PRIMARY KEY, stories TEXT NOT NULL)""")

    def selection(self):
        with self.storage.transaction() as db:
            row = db('SELECT stories FROM regional_spotlight WHERE id=1').fetchone()
        return json.loads(row[0]) if row else None

    def save(self, paths, expected):
        with self.storage.transaction(write=True) as db:
            if expected is None:
                result = db("""INSERT INTO regional_spotlight (id, stories) VALUES (1, ?)
                    ON CONFLICT(id) DO NOTHING""", (json.dumps(paths),))
            else:
                result = db('UPDATE regional_spotlight SET stories=? WHERE id=1 AND stories=?',
                            (json.dumps(paths), json.dumps(expected)))
            return result.rowcount == 1

    def stories(self, paths=None):
        names = self.app.jinja_env.globals['regional_state_names']
        wanted = set(paths) if paths is not None else None
        if wanted == set():
            return {}, True
        events = {}
        result = {}

        def include(story):
            path = story['path']
            if wanted is not None and path not in wanted:
                return
            slug = story['event_slug']
            if slug not in events:
                events[slug] = regional_event(self.db_file, slug)
            event = events[slug]
            if not event or not event['calendar_visible'] or event['state'] not in names:
                return
            state = event['state']
            result[path] = dict(story, state=state, state_name=names[state],
                                event_title=event['title'], sport=event['category'])

        for slug, articles in published_catalog().items():
            for key, article in articles.items():
                include(dict(article, event_slug=slug, story_slug=key, interview=False,
                             path=url_for('amateur_story', slug=slug, story_slug=key)))
        for story in state_feature_stories():
            state = story['state']
            if state in names and (wanted is None or story['path'] in wanted):
                result[story['path']] = dict(story, state_name=names[state])
        interviews_available = True
        if (wanted is None or any('/interviews/' in path for path in wanted)) and (
                feed := self.app.extensions.get('regional_interview_feed')):
            try:
                interviews = list(feed())
            except (sqlite3.Error, PostgresError) as error:
                self.app.logger.warning('Spotlight interview catalog unavailable (%s)', type(error).__name__)
                interviews_available = False
            else:
                for story in interviews:
                    if not story.get('coverage_sport'):
                        include(dict(story, type=story['kind']))
        return result, interviews_available

    def featured(self):
        try:
            selected = self.selection() or []
            stories, _ = self.stories(selected)
        except (sqlite3.Error, PostgresError) as error:
            self.app.logger.warning('National Spotlight temporarily unavailable (%s)', type(error).__name__)
            return []
        return [dict(stories[path], summary=without_sources(stories[path].get('summary')))
                for path in selected if path in stories]


def register_spotlight_desk(app, owner_signed_in):
    @app.route('/interview-desk/spotlight', methods=['GET', 'POST'])
    def desk_spotlight():
        if not owner_signed_in():
            if request.method == 'POST':
                abort(403)
            return redirect(url_for('interview_login', next='spotlight'))
        spotlight = app.extensions['regional_spotlight']
        stories, interviews_available = spotlight.stories()
        snapshot = spotlight.selection()
        stored = snapshot or []
        selected = [path for path in stored if path in stories]
        blocked = not interviews_available and any('/interviews/' in path for path in stored)
        status = 200
        error = ''
        if request.method == 'POST':
            fields = [request.form.getlist(f'story_{slot}') for slot in range(1, 4)]
            if any(len(values) != 1 for values in fields):
                abort(400)
            picks = [values[0] for values in fields if values[0]]
            if blocked:
                error, status = 'Interview publications are temporarily unavailable. Try saving again once they return.', 503
            elif request.form.get('selection') != selection_token(snapshot):
                error, status = 'The Spotlight changed in another tab. Review the latest selection before saving.', 409
            elif len(set(picks)) != len(picks) or any(path not in stories for path in picks):
                error, status = 'Choose a different published article for each position.', 422
            elif not spotlight.save(picks, expected=snapshot):
                flash('The Spotlight changed in another tab. Review the latest selection before saving.')
                return redirect(url_for('desk_spotlight'), code=303)
            else:
                flash('National Spotlight saved.' if picks else 'National Spotlight hidden.')
                return redirect(url_for('desk_spotlight'), code=303)

        groups = {}
        for story in sorted(stories.values(), key=publication_time, reverse=True):
            groups.setdefault(story['state_name'], []).append(story)
        return render_template('local_desk.html', view='spotlight', groups=sorted(groups.items()),
                               selected=selected, missing=len(stored) - len(selected),
                               selection=selection_token(snapshot), interviews_available=interviews_available,
                               blocked=blocked, error=error), status

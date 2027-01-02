"""Public fan picks for matchups on the current California Regional card."""

from datetime import datetime
from hashlib import sha256
import re
from secrets import token_urlsafe
import sqlite3

from flask import (
    abort, current_app, g, get_template_attribute, jsonify, make_response, redirect,
    render_template, request, url_for,
)
from itsdangerous import BadData, URLSafeTimedSerializer
from psycopg import Error as PostgresError

from amateur_coverage import event_bout_lineup, has_final_lineup
from amateur_events import PACIFIC, cached_amateur_lineup, regional_event
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_polls import PollStore, matchup_for


STORAGE_ERRORS = (sqlite3.Error, PostgresError)
VOTER_COOKIE = 'hotdog_regional_voter'


def poll_deadline(event):
    if event.get('starts_at'):
        return datetime.fromisoformat(event['starts_at']).astimezone(PACIFIC)
    return datetime.fromisoformat(event['date']).replace(tzinfo=PACIFIC)


def voting_is_open(event):
    return not has_final_lineup(event) and datetime.now(PACIFIC) < poll_deadline(event)


def voter_key():
    if 'regional_voter' not in g:
        cookie = request.cookies.get(VOTER_COOKIE, '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}', cookie):
            cookie = g.new_regional_voter = token_urlsafe(32)
        g.regional_voter = sha256(cookie.encode('ascii')).hexdigest()
    return g.regional_voter


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='regional-bout-pick')


def event_poll_views(event, slug, lineup):
    if not event['calendar_visible']:
        return {}
    pairs = [(bout, match) for bout in lineup
             if (match := matchup_for(bout['red'], bout['blue'])) is not None]
    if not pairs:
        return {}
    voter = voter_key()
    unavailable = False
    try:
        tallies = current_app.extensions['regional_polls'].tallies(slug, voter)
    except STORAGE_ERRORS as exc:
        current_app.logger.warning('Regional poll results unavailable (%s)', type(exc).__name__)
        tallies = {}
        unavailable = True
    locked = not voting_is_open(event)
    deadline = poll_deadline(event)
    label = f"{deadline:%b} {deadline.day}, {deadline:%I:%M %p %Z}".replace(', 0', ', ')
    if not event.get('starts_at'):
        label += ' (event start time unlisted)'
    forms = signer()
    views = {}
    for bout, match in pairs:
        tally = tallies.get(match.key, {})
        counts = tally.get('counts', {})
        red = counts.get(match.red_id, 0)
        blue = counts.get(match.blue_id, 0)
        total = red + blue
        red_percent = (red * 100 + total // 2) // total if total else 0
        views[bout['anchor']] = dict(
            key=match.key, total=total, picked=tally.get('pick'), locked=locked,
            unavailable=unavailable, closes_label=label,
            choices=[dict(key=match.red_id, name=bout['red'], votes=red, percent=red_percent),
                     dict(key=match.blue_id, name=bout['blue'], votes=blue, percent=100-red_percent if total else 0)],
            path=url_for('regional_poll', slug=slug, key=match.key),
            vote_path=url_for('submit_regional_pick', slug=slug, key=match.key),
            csrf=forms.dumps([slug, match.key, voter]) if not locked and not unavailable else '',
        )
    return views


def register_regional_polls(app, database_url):
    db_file = app.config['DB_FILE']
    app.extensions['regional_polls'] = PollStore(db_file, database_url)

    def current_bout(event, slug, key):
        lineup = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        for bout in lineup:
            match = matchup_for(bout['red'], bout['blue'])
            if match and match.key == key:
                return bout, match
        return None, None

    @app.template_global()
    def article_poll_link(event, slug, pair):
        if not event['calendar_visible'] or not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return None
        expected = matchup_for(*pair)
        if expected is None:
            return None
        bout, match = current_bout(event, slug, expected.key)
        if bout is None:
            return None
        return dict(path=url_for('regional_poll', slug=slug, key=match.key), is_open=voting_is_open(event),
                    red=bout['red'], blue=bout['blue'])

    @app.after_request
    def remember_voter(response):
        if 'regional_voter' in g:
            response.cache_control.no_store = True
            response.cache_control.private = True
            response.vary.add('Cookie')
        if 'new_regional_voter' in g:
            response.set_cookie(VOTER_COOKIE, g.new_regional_voter, max_age=365 * 86400, path='/',
                                httponly=True, samesite='Lax',
                                secure=request.is_secure or app.config['SESSION_COOKIE_SECURE'])
        return response

    @app.get('/regional/events/<slug>/picks/<key>')
    @app.post('/regional/events/<slug>/picks/<key>', endpoint='submit_regional_pick')
    def regional_poll(slug, key):
        # Shared poll URLs contain the original event ID. Resolve the current
        # matchup on the combined roster, including for an already open form.
        form_slug = slug
        if primary := REGIONAL_EVENT_ALIASES.get(slug):
            if request.method in ('GET', 'HEAD'):
                return redirect(url_for('regional_poll', slug=primary, key=key), code=301)
            slug = primary
        inline = request.method == 'POST' and request.accept_mimetypes.best_match(
            ('text/html', 'application/json')) == 'application/json'
        if request.method == 'POST':
            request.max_content_length = 4096
        event = regional_event(db_file, slug)
        if event is None or not event['calendar_visible']:
            if inline:
                return jsonify(message='This event is no longer available for voting.'), 404
            abort(404)
        bout, match = current_bout(event, slug, key)
        if bout is None:
            if inline:
                return jsonify(message='This matchup has changed. Check the current lineup for open polls.'), 404
            return render_template('regional_poll.html', event=event, event_slug=slug, poll=None, bout=None), 404

        def render_poll(message='', status=200):
            poll = event_poll_views(event, slug, [bout])[bout['anchor']]
            if inline:
                view = 'event' if request.form.get('view') == 'event' else 'poll'
                ballot = get_template_attribute('bout_poll.html', 'ballot')
                if poll['unavailable'] and status == 200:
                    return jsonify(message='Your pick was saved. Results are temporarily unavailable.'), 503
                return jsonify(html=ballot(poll, slug, view), message=message), status
            return make_response(render_template('regional_poll.html', event=event, event_slug=slug, bout=bout,
                                                 poll=poll, message=message), status)

        if request.method == 'GET':
            return render_poll()
        if not voting_is_open(event):
            return render_poll('Voting has closed for this card.', 409)
        voter = voter_key()
        try:
            claim = signer().loads(request.form.get('csrf', ''), max_age=86400)
        except BadData:
            claim = None
        if claim != [form_slug, key, voter]:
            return render_poll('Your voting form expired. Allow cookies and pick again below.', 400)
        choice = request.form.get('choice', '')
        if choice not in (match.red_id, match.blue_id):
            return render_poll('Choose a fighter from this matchup.', 422)
        try:
            current_app.extensions['regional_polls'].vote(slug, match, voter, choice)
        except STORAGE_ERRORS as exc:
            current_app.logger.warning('Regional vote unavailable (%s)', type(exc).__name__)
            return render_poll('We couldn’t confirm your pick. Please try again.', 503)
        if inline:
            return render_poll('Pick saved.')
        if request.form.get('view') == 'event':
            return redirect(url_for('amateur_event_page', slug=slug, _anchor='poll-' + key), code=303)
        return redirect(url_for('regional_poll', slug=slug, key=key), code=303)

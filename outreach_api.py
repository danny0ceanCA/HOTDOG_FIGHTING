"""Scoped promoter outreach and research submissions."""

from datetime import datetime
from hashlib import sha256
import os
import re
from secrets import compare_digest, token_urlsafe
from time import time

from flask import jsonify, request, url_for

from amateur_events import PACIFIC
from desk_outreach import lineup_message
from nationwide_store import EDITORIAL_DAYS
from outreach_submissions import EMAIL, contact_submission, field, lineup_submission
from regional_discussion import STORAGE_ERRORS


PREFIX = '/api/lineup-outreach'
FROM_ADDRESS = 'contact@hotdogfighting.com'


def register_outreach_api(app, assignment_leads):
    expected = os.getenv('HOTDOG_OUTREACH_KEY_SHA256', '')

    def reply(payload, status=200):
        response = jsonify(payload)
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Robots-Tag'] = 'noindex'
        if status == 401:
            response.headers['WWW-Authenticate'] = 'Bearer realm="lineup-outreach"'
        return response

    def authorize():
        if not re.fullmatch('[a-f0-9]{64}', expected):
            return reply({'error': 'Outreach API is disabled.'}, 404)
        auth = request.authorization
        token = auth.token if auth and auth.type == 'bearer' and auth.token else ''
        if (len(token) != 43 or not token.isascii()
                or not compare_digest(sha256(token.encode()).hexdigest(), expected)):
            return reply({'error': 'A valid outreach API key is required.'}, 401)
        if not app.extensions.get('nationwide'):
            return reply({'error': 'The outreach database is unavailable.'}, 503)
        return None

    def queue(store):
        contacts = {row[0]: row[1] for row in store.outreach_records()}
        leads = sorted(assignment_leads(), key=lambda row: (row['days'] > EDITORIAL_DAYS, row['day'], row['slug']))
        for row in leads:
            if row['bouts']:
                continue
            email = contacts.get(row['request_slug'], '')
            valid_contact = len(email) <= 254 and EMAIL.fullmatch(email)
            yield row, email if valid_contact else ''

    @app.get(PREFIX + '/queue')
    def lineup_outreach_queue():
        if (denied := authorize()) is not None:
            return denied
        try:
            cards = [dict(event=row['request_slug'], title=row['title'], state=row['state'],
                          date=row['day'], status=row['request_status'] if row['has_request'] else (
                              'Ready' if email else 'Needs contact'))
                     for row, email in queue(app.extensions['nationwide'])]
        except STORAGE_ERRORS:
            return reply({'error': 'The outreach queue is temporarily unavailable.'}, 503)
        return reply({'cards': cards})

    @app.post(PREFIX + '/claim')
    def lineup_outreach_claim():
        if (denied := authorize()) is not None:
            return denied
        store = app.extensions['nationwide']
        try:
            for row, email in queue(store):
                if not email or row['has_request']:
                    continue
                slug = row['request_slug']
                reservation = token_urlsafe(24)
                if not store.reserve_lineup_draft(slug, reservation, int(time()), email, row['day']):
                    continue
                url = 'https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug)
                title = ' '.join(row['title'].split())
                return reply({'draft': dict(reservation=reservation, event=slug, from_address=FROM_ADDRESS,
                                            to=email, subject=f'Bout lineup for {title}',
                                            body=lineup_message(title, row['day'], url))})
        except STORAGE_ERRORS:
            return reply({'error': 'The outreach queue is temporarily unavailable.'}, 503)
        return reply({'draft': None})

    @app.post(PREFIX + '/drafted')
    def lineup_outreach_drafted():
        if (denied := authorize()) is not None:
            return denied
        request.max_content_length = 2048
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return reply({'error': 'Send a JSON draft receipt.'}, 400)
        reservation, draft_id = data.get('reservation'), data.get('draft_id')
        if (not isinstance(reservation, str) or not re.fullmatch('[A-Za-z0-9_-]{32}', reservation)
                or not isinstance(draft_id, str) or not re.fullmatch('[A-Za-z0-9_-]{1,160}', draft_id)):
            return reply({'error': 'Provide the reservation and the Gmail draft ID.'}, 400)
        try:
            saved = app.extensions['nationwide'].record_lineup_draft(reservation, draft_id)
        except STORAGE_ERRORS:
            return reply({'error': 'The outreach receipt could not be recorded.'}, 503)
        if not saved:
            return reply({'error': 'The reservation is unknown or has a different Gmail draft.'}, 409)
        return reply({'recorded': True})

    def submit_research(lineup=False):
        if (denied := authorize()) is not None:
            return denied
        request.max_content_length = 32768
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return reply({'error': 'Send one event as a JSON object.'}, 400)
        try:
            slug = field(data, 'event', 128, True)
            day = field(data, 'date', 10, True)
            submission = lineup_submission(data) if lineup else contact_submission(data)
        except ValueError as exc:
            return reply({'error': str(exc)}, 400)
        store = app.extensions['nationwide']
        try:
            entry = store.card(slug)
            if not entry:
                return reply({'error': 'Use the event ID from the queue.'}, 404)
            _, card = entry
            today = datetime.now(PACIFIC).date().isoformat()
            if (card['date'] != day or day < today
                    or card.get('duplicate_of') or not card.get('calendar_visible', True)):
                return reply({'error': 'The current upcoming event and date must match.'}, 409)
            kind = 'lineup' if lineup else submission['kind']
            revision = store.save_outreach_submission(slug, kind, token_urlsafe(18), day, submission)
            saved_email = (kind == 'promoter' and bool(submission['email'])
                           and store.activate_promoter_contact(slug, revision, today))
        except STORAGE_ERRORS:
            return reply({'error': 'The research submission could not be saved.'}, 503)
        return reply({'saved': True, 'saved_for_review': not saved_email,
                      'email_saved_for_outreach': saved_email, 'event': slug,
                      'review_path': url_for('desk_lineup_request', slug=slug)})

    @app.post(PREFIX + '/contacts')
    def lineup_outreach_submit_contact():
        return submit_research()

    @app.post(PREFIX + '/lineups')
    def lineup_outreach_submit_lineup():
        return submit_research(lineup=True)

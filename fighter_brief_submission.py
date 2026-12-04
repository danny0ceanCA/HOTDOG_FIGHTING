"""Scoped browser submission for researched fighter briefs."""

from datetime import date
import hashlib
import json
from secrets import compare_digest, token_urlsafe
from urllib.parse import urlsplit

from flask import abort, make_response, redirect, render_template, request, session, url_for

from interview_storage import FighterBrief
from regional_discussion import STORAGE_ERRORS


def brief_payload(raw, opponents, *, event_slug=None):
    payload = json.loads(raw)
    if event_slug is not None and (not isinstance(payload, dict) or payload.get('event') != event_slug):
        raise ValueError(f'This card requires the event field "{event_slug}". Check the event on the research batch.')
    rows = payload.get('briefs') if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 40:
        raise ValueError('Submit a JSON object with 1 to 40 entries in briefs.')

    updates = {}
    mismatches = []
    seen = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f'Row {index} must be an object.')
        fighter, opponent, background, verified = (row.get(key) for key in ('fighter', 'opponent', 'background', 'verified_on'))
        if not all(isinstance(value, str) and value.strip() for value in (fighter, opponent, background, verified)):
            raise ValueError(f'Row {index} needs fighter, opponent, background, and verified_on.')
        fighter, opponent, background = fighter.strip(), opponent.strip(), background.strip()
        if fighter in seen or len(fighter) > 120 or len(opponent) > 120:
            raise ValueError(f'Row {index} has a duplicate or invalid fighter or opponent name.')
        seen.add(fighter)
        if opponents.get(fighter) != opponent:
            mismatches.append(fighter)
            continue
        try:
            day = date.fromisoformat(verified)
        except ValueError:
            raise ValueError(f'Row {index} needs a YYYY-MM-DD verification date.') from None
        questions, sources = row.get('questions'), row.get('sources')
        if len(background) > 1200 or day.isoformat() != verified or day > date.today():
            raise ValueError(f'Row {index} needs a valid check date and background of at most 1,200 characters.')
        if (not isinstance(questions, list) or not 1 <= len(questions) <= 2
                or any(not isinstance(question, str) or not 0 < len(question.strip()) <= 240 for question in questions)):
            raise ValueError(f'Row {index} needs one or two short interview questions.')
        if not isinstance(sources, list) or not 1 <= len(sources) <= 5:
            raise ValueError(f'Row {index} needs one to five public source URLs.')
        for source in sources:
            if not isinstance(source, str) or len(source) > 500:
                raise ValueError(f'Row {index} has an invalid source URL.')
            try:
                parsed = urlsplit(source)
                valid = parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password
            except ValueError:
                valid = False
            if not valid:
                raise ValueError(f'Row {index} sources must be public HTTPS links.')
        questions_text = '\n'.join(question.strip() for question in questions)
        sources_text = '\n'.join(sources)
        updates[fighter] = FighterBrief(opponent, f'{background}\n\nInterview leads:\n{questions_text}'
                                                  f'\n\nSources checked {verified}:\n{sources_text}', day)
    return updates, mismatches


def register_brief_submission(app, events, get_store, upload_key_hash, get_event=None):
    scope = hashlib.sha256(upload_key_hash.encode()).hexdigest()

    @app.route('/fighter-briefs', methods=['GET', 'POST'])
    def fighter_briefs_submission():
        catalog = events() if callable(events) else events
        request.max_content_length = 65536
        signed_in = session.get('brief_upload_scope') == scope
        slug = request.form.get('event') if request.method == 'POST' else request.args.get('event')
        slug = slug or next(iter(catalog), None)
        if slug is not None and slug not in catalog:
            abort(404)
        csrf = session.setdefault('csrf', token_urlsafe(24))
        changed = None
        mismatches = []
        card = (get_event(slug) if get_event else catalog[slug]) if slug else {'bouts': []}
        selected_roster = [(fighter, opponent) for red, blue, _, _ in card['bouts']
                           for fighter, opponent in ((red, blue), (blue, red))]

        def render(error='', status=200):
            response = make_response(render_template('fighter_brief_submission.html', signed_in=signed_in,
                                                    events=catalog, slug=slug, csrf=csrf, error=error,
                                                    roster=selected_roster, changed=changed, mismatches=mismatches), status)
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            response.headers['X-Robots-Tag'] = 'noindex'
            return response

        if request.method == 'GET':
            return render()
        if not compare_digest(csrf.encode(), request.form.get('csrf', '').encode()):
            abort(400)
        action = request.form.get('action')
        if action == 'sign-in':
            supplied_hash = hashlib.sha256(request.form.get('upload_key', '').encode()).hexdigest()
            if not compare_digest(upload_key_hash, supplied_hash):
                return render('The brief submission passcode was rejected.', 403)
            session['brief_upload_scope'] = scope
            session.permanent = True
            return redirect(url_for('fighter_briefs_submission', event=slug))
        if not signed_in:
            abort(403)
        if action == 'sign-out':
            session.pop('brief_upload_scope', None)
            return redirect(url_for('fighter_briefs_submission'))
        if action != 'submit':
            abort(400)
        if not selected_roster:
            return render('This event has no confirmed matchups to import.', 422)
        raw = request.form.get('briefs', '')
        try:
            payload = json.loads(raw)
            has_event = isinstance(payload, dict) and 'event' in payload
            updates, mismatches = brief_payload(raw, dict(selected_roster), event_slug=slug if has_event else None)
        except json.JSONDecodeError:
            return render('Paste a valid JSON batch.', 400)
        except ValueError as error:
            return render(str(error), 400)
        try:
            changed = get_store().submit_briefs(slug, updates) if updates else 0
        except STORAGE_ERRORS:
            return render('Brief storage is unavailable. Keep the batch and retry later.', 503)
        return render()

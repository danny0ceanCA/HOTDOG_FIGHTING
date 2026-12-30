"""Scoped browser submission for researched fighter briefs."""

from datetime import date, datetime
import hashlib
import json
from time import time
from secrets import compare_digest, token_urlsafe
from urllib.parse import urlsplit

from flask import abort, make_response, redirect, render_template, request, session, url_for

from amateur_events import PACIFIC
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

    @app.route('/fighter-briefs/outreach', methods=['GET', 'POST'])
    def fighter_outreach():
        nationwide = app.extensions.get('nationwide')
        if not nationwide or session.get('brief_upload_scope') != scope:
            abort(403)
        headers = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex'}
        csrf = session.setdefault('csrf', token_urlsafe(24))

        def page(**fields):
            return render_template('fighter_outreach.html', csrf=csrf, **fields), 200, headers

        def notice(slug, item):
            if not item:
                abort(409)
            public_url = 'https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug)
            recipient, source, title = item
            return page(event=slug, recipient=recipient, source=source,
                        subject=f'Your {title} page on Hotdog Fighting',
                        body=f"Hi, the Hotdog Fighting event page for {title} is live.\n\n{public_url}\n\n"
                        "Feel free to share it. We’re preparing a preview as the lineup is confirmed. "
                        "If a detail changes, reply with the updated card.")

        if request.method == 'GET':
            if slug := request.args.get('event'):
                return notice(slug, nationwide.pending_notice(slug))
            queue = []
            history = []
            today = datetime.now(PACIFIC).date().isoformat()
            for slug, _, _, raw in nationwide.outreach():
                card = json.loads(raw)
                if card.get('calendar_visible', True) and card['date'] >= today:
                    queue.append(dict(event=slug, title=card['name'], date=card['date']))
            for slug, email, source, raw, claimed, sent, replied, note in nationwide.outreach_history():
                card = json.loads(raw)
                history.append(dict(event=slug, title=card['name'], date=card['date'], email=email, source=source,
                                    claimed=datetime.fromtimestamp(claimed, PACIFIC),
                                    sent=datetime.fromtimestamp(sent, PACIFIC) if sent is not None else None,
                                    replied=datetime.fromtimestamp(replied, PACIFIC) if replied is not None else None,
                                    note=note, open=card.get('calendar_visible', True) and card['date'] >= today))
            return page(events=queue, history=history)
        if not compare_digest(csrf.encode(), request.form.get('csrf', '').encode()):
            abort(400)
        slug, action = request.form.get('event', ''), request.form.get('action')
        now = int(time())
        if action == 'claim':
            return notice(slug, nationwide.claim_outreach(slug, now))
        if action == 'sent' and nationwide.mark_sent(slug, now):
            return redirect(url_for('fighter_outreach'), code=303)
        if action == 'reply':
            note = request.form.get('note', '').strip()
            if len(note) > 1000:
                abort(400)
            if nationwide.mark_replied(slug, now, note):
                return redirect(url_for('fighter_outreach') + '#outreach-history', code=303)
        abort(409)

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

        if request.method == 'GET' and slug and slug.endswith(('-mun6f9ok','-mvixliwr','-mw2m20qv','-mwtn8ry0')):
            app.logger.warning('CAMO form audit %s entries=%d roster=%s', slug, len(selected_roster),
                               hashlib.sha256(json.dumps(sorted(selected_roster)).encode()).hexdigest())

        def render(error='', status=200):
            nationwide = app.extensions.get('nationwide')
            pending = [key for key in nationwide.pending(date.today()) if key in catalog] if nationwide and signed_in else []
            response = make_response(render_template('fighter_brief_submission.html', signed_in=signed_in,
                                                    events=catalog, slug=slug, csrf=csrf, error=error,
                                                    roster=selected_roster, changed=changed, mismatches=mismatches,
                                                    pending=pending, outreach=bool(nationwide)), status)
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

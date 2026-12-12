"""Token-authenticated fighter research queue and batch intake."""

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from secrets import compare_digest
import json
import os
import re

from flask import jsonify, request, url_for
from werkzeug.exceptions import NotFound, RequestEntityTooLarge

from amateur_events import PACIFIC
from desk_fighters import upcoming_fighter_cards
from fighter_brief_submission import brief_payload
from nationwide_store import STATES
from regional_discussion import STORAGE_ERRORS
from regional_polls import matchup_for


def confirmed_opponents(pairs, holds):
    held_keys = {match.key for pair in holds if (match := matchup_for(*pair))}
    opponents = defaultdict(set)
    roster = {}
    for fighter, opponent in pairs:
        if match := matchup_for(fighter, opponent):
            opponents[match.red_id].add(match.blue_id)
            opponents[match.blue_id].add(match.red_id)
            roster.setdefault((match.red_id, match.blue_id), (fighter, opponent, match.key))
    return {fighter: opponent for (red, blue), (fighter, opponent, matchup) in roster.items()
            if matchup not in held_keys and len(opponents[red]) == len(opponents[blue]) == 1}


def register_fighter_brief_api(app, get_cards, get_event, get_roster, get_store):
    try:
        keys = json.loads(os.getenv('HOTDOG_BRIEFS_API_KEY_HASHES', '{}'))
        if not isinstance(keys, dict) or any(not isinstance(key, str) or not re.fullmatch('[a-f0-9]{64}', key)
                                             for key in keys.values()):
            raise ValueError
        hashes = tuple(keys.values())
    except ValueError:
        app.logger.error('Fighter Briefs API key configuration is invalid.')
        hashes = ()

    def reply(body, status=200):
        response = jsonify(body)
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Robots-Tag'] = 'noindex'
        if status == 401:
            response.headers['WWW-Authenticate'] = 'Bearer realm="fighter-briefs"'
        return response

    def authorize():
        if not hashes:
            return reply({'error': 'Fighter Briefs API is disabled.'}, 404)
        auth = request.authorization
        token = auth.token if auth and auth.type == 'bearer' and auth.token else ''
        if 32 <= len(token) <= 256 and token.isascii():
            digest = sha256(token.encode()).hexdigest()
            if any(compare_digest(digest, expected) for expected in hashes):
                return None
        return reply({'error': 'A valid Fighter Briefs API key is required.'}, 401)

    def event_opponents(slug, event):
        return confirmed_opponents(get_roster(slug, event), event.get('research_holds', ()))

    @app.get('/api/fighter-briefs/queue')
    def fighter_brief_api_queue():
        if (denied := authorize()) is not None:
            return denied
        state = request.args.get('state', '').strip().casefold()
        sport = request.args.get('sport', '')
        event = request.args.get('event', '')
        days = request.args.get('days', type=int) if 'days' in request.args else (365 if event else 30)
        if ((state and state not in STATES) or sport not in ('', 'mma', 'boxing')
                or days is None or not 1 <= days <= 365):
            return reply({'error': 'Use a state code, mma or boxing, and a days value from 1 to 365.'}, 400)
        today = datetime.now(PACIFIC).date()
        end = (today + timedelta(days=days - 1)).isoformat()
        try:
            cards = upcoming_fighter_cards(app, get_cards, state=state, sport=sport, end=end)
            if event:
                cards = [card for card in cards if card['slug'] == event]
            briefs = get_store().desk_briefs([card['slug'] for card in cards])
            assignments = []
            for card in cards:
                slug = card['slug']
                try:
                    roster_event = get_event(slug)
                except NotFound:
                    continue
                if not roster_event['calendar_visible'] or roster_event['end_date'] < today.isoformat():
                    continue
                missing = [{'fighter': fighter, 'opponent': opponent}
                           for fighter, opponent in event_opponents(slug, roster_event).items()
                           if (slug, fighter, opponent) not in briefs]
                if missing:
                    assignments.append(dict(event=slug, title=card['title'], date=card['date'], state=card['state'],
                                            sport=card['sport'], fighters=missing,
                                            url='https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug)))
        except STORAGE_ERRORS:
            return reply({'error': 'The research queue is temporarily unavailable.'}, 503)
        return reply({'as_of': today.isoformat(), 'cards': assignments})

    @app.post('/api/fighter-briefs')
    def fighter_brief_api_submit():
        if (denied := authorize()) is not None:
            return denied
        if not request.is_json:
            return reply({'error': 'Send application/json.'}, 415)
        request.max_content_length = 65536
        try:
            payload = request.get_json(silent=True)
            raw = json.dumps(payload, ensure_ascii=False)
            raw.encode('utf-8')
        except RequestEntityTooLarge:
            return reply({'error': 'The JSON batch exceeds 64 KiB.'}, 413)
        except (RecursionError, UnicodeError, ValueError):
            return reply({'error': 'Send valid JSON with UTF-8 text and a flat briefs array.'}, 400)
        slug = payload.get('event') if isinstance(payload, dict) else None
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,127}', slug):
            return reply({'error': 'Include the event slug and a briefs array.'}, 400)
        try:
            store = get_store()
            previous = store.stored_briefs(slug)
            event = get_event(slug)
            if not event['calendar_visible'] or event['end_date'] < datetime.now(PACIFIC).date().isoformat():
                return reply({'error': 'The event is not an upcoming listed card.'}, 404)
            updates, mismatches = brief_payload(raw, event_opponents(slug, event), event_slug=slug)
            if any('\x00' in brief.text for brief in updates.values()):
                return reply({'error': 'Brief text contains an invalid control character.'}, 422)
            existing = [name for name, brief in updates.items() if name in previous
                        and previous[name].opponent == brief.opponent and previous[name].text.strip()]
            pending = {name: brief for name, brief in updates.items() if name not in existing}
            saved = store.submit_missing_briefs(slug, pending, previous) if pending else []
        except NotFound:
            return reply({'error': 'The event is not an upcoming listed card.'}, 404)
        except ValueError as error:
            return reply({'error': str(error)}, 422)
        except STORAGE_ERRORS:
            return reply({'error': 'Brief storage is temporarily unavailable. Retry the batch.'}, 503)
        return reply(dict(event=slug, saved=saved, already_on_file=existing,
                          conflicts=[name for name in pending if name not in saved], roster_mismatches=mismatches))

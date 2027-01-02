"""Token-authenticated fighter research queue and batch intake."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from secrets import compare_digest
import json
import os
import re

from flask import g, jsonify, request, url_for
from werkzeug.exceptions import NotFound, RequestEntityTooLarge

from amateur_events import PACIFIC
from brief_assignments import available_research
from fighter_brief_submission import brief_payload
from interview_submission_api import submitted_interview
from interview_storage import STANDALONE_SLUG
from nationwide_store import DISCOVERY_DAYS, EDITORIAL_DAYS, OUTREACH_LEAD_DAYS, STATES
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


def parse_filters(fields, *, default_days):
    state, sport, event = (fields.get(key, '') for key in ('state', 'sport', 'event'))
    if not all(isinstance(value, str) for value in (state, sport, event)):
        raise ValueError('Use text for state, sport and event.')
    state = state.strip().casefold()
    if event and not re.fullmatch('[a-z0-9][a-z0-9_-]{0,127}', event):
        raise ValueError('Use an event slug from the queue.')
    days = fields.get('days', 365 if event else default_days)
    if isinstance(days, str) and re.fullmatch('[0-9]{1,3}', days):
        days = int(days)
    if ((state and state not in STATES) or sport not in ('', 'mma', 'boxing')
            or type(days) is not int or not 1 <= days <= 365):
        raise ValueError('Use a state code, mma or boxing, and a days value from 1 to 365.')
    return state, sport, event, days


def priority(day, today):
    days_left = (date.fromisoformat(day) - today).days
    if OUTREACH_LEAD_DAYS <= days_left <= EDITORIAL_DAYS:
        return 'outreach'
    return 'fight-week' if days_left < OUTREACH_LEAD_DAYS else 'advance'


def register_fighter_brief_api(app, get_cards, get_event, get_roster, get_store, *, article_writer_ready=False):
    try:
        keys = json.loads(os.getenv('HOTDOG_BRIEFS_API_KEY_HASHES', '{}'))
        if not isinstance(keys, dict) or any(not name.strip() or '\x00' in name or not isinstance(key, str)
                                             or not re.fullmatch('[a-f0-9]{64}', key) for name, key in keys.items()):
            raise ValueError
    except ValueError:
        app.logger.error('Fighter Briefs API key configuration is invalid.')
        keys = {}

    def reply(body, status=200):
        response = jsonify(body)
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Robots-Tag'] = 'noindex'
        if status == 401:
            response.headers['WWW-Authenticate'] = 'Bearer realm="fighter-briefs"'
        return response

    def authorize():
        if not keys:
            return reply({'error': 'Fighter Briefs API is disabled.'}, 404)
        auth = request.authorization
        token = auth.token if auth and auth.type == 'bearer' and auth.token else ''
        if 32 <= len(token) <= 256 and token.isascii():
            digest = sha256(token.encode()).hexdigest()
            for contributor, expected in keys.items():
                if compare_digest(digest, expected):
                    g.brief_contributor = contributor
                    # Research only needs the current event and pairing, never the article catalog.
                    g.nationwide_articles = {}
                    return None
        return reply({'error': 'A valid Fighter Briefs API key is required.'}, 401)

    def event_opponents(slug, event):
        return confirmed_opponents(get_roster(slug, event), event.get('research_holds', ()))

    def research_cards(today, filters, *, claiming=False):
        state, sport, event, days = filters
        # The original queue counts today. Automated outreach starts tomorrow.
        end = (today + timedelta(days=days if claiming else days - 1)).isoformat()
        g.nationwide_cards, g.nationwide_lineups = {}, {}
        local = {} if event else get_cards()
        covered = set()
        if nationwide := app.extensions.get('nationwide'):
            g.nationwide_cards, g.nationwide_lineups, covered = nationwide.research_snapshot(
                event, state, sport, end, today.isoformat() if claiming else None, local)
        slugs = [event] if event else dict.fromkeys([*local, *g.nationwide_cards])
        cards = []
        for slug in slugs:
            shared = g.nationwide_cards.get(slug)
            if shared and not app.extensions.get('local_regional_cards'):
                category, listing = shared
                if ((state and listing['state'] != state) or (sport and category != sport)
                        or listing['date'] > end or (claiming and listing['date'] <= today.isoformat())):
                    continue
            try:
                card = get_event(slug)
            except NotFound:
                continue
            if (not card['calendar_visible'] or card['end_date'] < today.isoformat() or card['date'] > end
                    or (claiming and card['date'] <= today.isoformat())
                    or (state and card['state'] != state) or (sport and card['category'] != sport)):
                continue
            fighters = [{'fighter': fighter, 'opponent': opponent}
                        for fighter, opponent in event_opponents(slug, card).items()]
            if not fighters:
                continue
            entry = dict(event=slug, title=card['title'], date=card['date'], state=card['state'],
                         sport=card['category'], fighters=fighters,
                         url='https://hotdogfighting.com' + url_for('amateur_event_page', slug=slug))
            if claiming:
                entry['priority'] = priority(card['date'], today)
                if card.get('articles'):
                    covered.add(slug)
                lineup = card.get('lineup') or g.nationwide_lineups.get(slug) or ()
                featured = {row.get(side) for row in lineup for side in ('red', 'blue')
                            if re.search(r'\b(?:title|championship|main event)\b', row.get('details') or '', re.I)}
                fighters.sort(key=lambda row: row['fighter'] not in featured)
            cards.append(entry)
        tiers = {'outreach': 0, 'fight-week': 1, 'advance': 2}
        return sorted(cards, key=lambda row: (tiers.get(row.get('priority'), 0), row['date'],
                                              claiming and row['event'] in covered,
                                              row['title'].casefold(), row['event']))

    @app.get('/api/fighter-briefs/queue')
    def fighter_brief_api_queue():
        if (denied := authorize()) is not None:
            return denied
        today = datetime.now(PACIFIC).date()
        try:
            filters = parse_filters(request.args, default_days=30)
        except ValueError as error:
            return reply({'error': str(error)}, 400)
        try:
            cards = research_cards(today, filters)
            briefs = get_store().desk_briefs([card['event'] for card in cards])
            cards = [dict(card, fighters=missing) for card, missing in available_research(cards, briefs) if missing]
        except STORAGE_ERRORS:
            return reply({'error': 'The research queue is temporarily unavailable.'}, 503)
        return reply({'as_of': today.isoformat(), 'cards': cards})

    def read_batch():
        if not request.is_json:
            return None, reply({'error': 'Send application/json.'}, 415)
        request.max_content_length = 65536
        try:
            payload = request.get_json(silent=True)
            json.dumps(payload, ensure_ascii=False).encode('utf-8')
        except RequestEntityTooLarge:
            return None, reply({'error': 'The JSON batch exceeds 64 KiB.'}, 413)
        except (RecursionError, UnicodeError, ValueError):
            return None, reply({'error': 'Send valid JSON with UTF-8 text and a flat briefs array.'}, 400)
        if not isinstance(payload, dict):
            return None, reply({'error': 'Send a JSON object.'}, 400)
        if 'claim_id' in payload and (not isinstance(payload['claim_id'], str)
                                      or not re.fullmatch('[a-zA-Z0-9_-]{32}', payload['claim_id'])):
            return None, reply({'error': 'Use the claim_id from your current assignment.'}, 400)
        return payload, None

    @app.post('/api/interview-articles')
    @app.post('/api/interview-articles/test', defaults={'test_only': True})
    def interview_article_submit(test_only=False):
        if (denied := authorize()) is not None:
            return denied
        if g.brief_contributor != 'aiden-dot':
            return reply({'error': 'This key cannot submit interview articles.'}, 403)
        payload, error = read_batch()
        if error is not None:
            return error
        if test_only:
            example = {
                'submission_id': 'example-interview-001',
                'guest': 'Example Guest',
                'role': 'Fighter',
                'sport': 'mma',
                'state': 'ca',
                'on_record': True,
                'transcript': [
                    {'speaker': 'guest', 'text': 'In this fictional interview I describe adding an extra round of '
                     'footwork drills after each practice and cutting down the length of my combinations '
                     'so I can leave the pocket sooner.'},
                ],
            }
            payload = payload or example
        slug = payload.get('event', STANDALONE_SLUG)
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,127}', slug):
            return reply({'error': 'Use a valid event ID or omit event for a standalone interview.'}, 400)
        try:
            if slug == STANDALONE_SLUG:
                sport = payload.get('sport')
                state = payload.get('state', 'ca')
                if not isinstance(state, str) or state.strip().lower() not in app.jinja_env.globals['regional_state_names']:
                    raise ValueError('Use a two-letter state code for the standalone interview.')
                state = state.strip().lower()
            else:
                event = get_event(slug)
                if not event['calendar_visible']:
                    raise NotFound()
                sport = event['category']
                state = event.get('state', 'ca')
            item = submitted_interview(payload, slug, sport, g.brief_contributor)
            if slug == STANDALONE_SLUG:
                item.coverage_state = state
            if test_only:
                return reply(dict(
                    valid=True, test_only=True, queued=False, published=False,
                    event=None if slug == STANDALONE_SLUG else slug, sport=sport, state=state,
                    writer_configured=article_writer_ready, submission_id=payload['submission_id'],
                    submission_endpoint='/api/interview-articles', example_payload=example,
                    event_instructions='For standalone interviews send state and sport. For event coverage, replace both '
                                       'with event using the slug from the event URL.',
                    transcript_instructions='Send transcript or summary with at least 25 words of on-record '
                                            'material. Label transcript turns guest or interviewer for direct quotes.',
                ))
            if not article_writer_ready:
                return reply({'error': 'Interview writing is temporarily unavailable.'}, 503)
            with get_store().card(slug, write=True) as entries:
                existing = entries.setdefault(item.storage_pair, item)
                if (existing.submission_fingerprint != item.submission_fingerprint
                        or (slug == STANDALONE_SLUG and existing.coverage_state != state)):
                    return reply({'error': 'This submission ID already belongs to different material.'}, 409)
                created = existing is item
                result = dict(event=slug, state=state, submission_id=payload['submission_id'], article_state=existing.article_state,
                              publish_after=existing.publish_after, published=existing.status == 'Published')
            return reply(result, 201 if created else 200)
        except NotFound:
            return reply({'error': 'No listed event matches that ID.'}, 404)
        except ValueError as exc:
            return reply({'error': str(exc)}, 422)
        except STORAGE_ERRORS:
            return reply({'error': 'Interview storage is temporarily unavailable. Retry the same submission ID.'}, 503)

    @app.post('/api/fighter-briefs/claim')
    def fighter_brief_api_claim():
        if (denied := authorize()) is not None:
            return denied
        payload, error = read_batch()
        if error is not None:
            return error
        limit = payload.get('limit', 10)
        if type(limit) is not int or not 1 <= limit <= 20:
            return reply({'error': 'Use a limit from 1 to 20.'}, 400)
        try:
            filters = parse_filters(payload, default_days=DISCOVERY_DAYS)
        except ValueError as error:
            return reply({'error': str(error)}, 400)
        try:
            cards = research_cards(datetime.now(PACIFIC).date(), filters, claiming=True)
            assignment = get_store().claim_briefs(cards, g.brief_contributor, limit)
        except STORAGE_ERRORS:
            return reply({'error': 'The research queue is temporarily unavailable.'}, 503)
        return reply({'assignment': assignment})

    @app.post('/api/fighter-briefs/release')
    def fighter_brief_api_release():
        if (denied := authorize()) is not None:
            return denied
        payload, error = read_batch()
        if error is not None:
            return error
        hours = payload.get('defer_hours', 24)
        if 'claim_id' not in payload or type(hours) is not int or not 0 <= hours <= 168:
            return reply({'error': 'Provide claim_id and optionally defer_hours from 0 to 168.'}, 400)
        try:
            count = get_store().release_briefs(g.brief_contributor, payload['claim_id'], hours)
        except STORAGE_ERRORS:
            return reply({'error': 'Brief storage is temporarily unavailable. Retry the release.'}, 503)
        return reply({'released': count})

    @app.post('/api/fighter-briefs')
    def fighter_brief_api_submit():
        if (denied := authorize()) is not None:
            return denied
        payload, error = read_batch()
        if error is not None:
            return error
        slug = payload.get('event')
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,127}', slug):
            return reply({'error': 'Include the event slug and a briefs array.'}, 400)
        try:
            store = get_store()
            previous = store.stored_briefs(slug)
            event = get_event(slug)
            if not event['calendar_visible'] or event['end_date'] < datetime.now(PACIFIC).date().isoformat():
                return reply({'error': 'The event is not an upcoming listed card.'}, 404)
            updates, mismatches = brief_payload(json.dumps(payload), event_opponents(slug, event), event_slug=slug)
            if any('\x00' in brief.text for brief in updates.values()):
                return reply({'error': 'Brief text contains an invalid control character.'}, 422)
            existing = [name for name, brief in updates.items() if name in previous
                        and previous[name].opponent == brief.opponent and previous[name].text.strip()]
            pending = {name: brief for name, brief in updates.items() if name not in existing}
            saved = store.submit_missing_briefs(slug, pending, previous, contributor=g.brief_contributor,
                                                claim_id=payload.get('claim_id')) if pending else []
        except NotFound:
            return reply({'error': 'The event is not an upcoming listed card.'}, 404)
        except ValueError as error:
            return reply({'error': str(error)}, 422)
        except STORAGE_ERRORS:
            return reply({'error': 'Brief storage is temporarily unavailable. Retry the batch.'}, 503)
        return reply(dict(event=slug, saved=saved, already_on_file=existing,
                          conflicts=[name for name in pending if name not in saved], roster_mismatches=mismatches))

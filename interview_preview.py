"""Run the local Amateur interview workflow preview."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
from secrets import compare_digest, token_urlsafe
from socket import gaierror
from threading import Timer
from textwrap import shorten
from time import monotonic, time
from unicodedata import normalize
from urllib.error import HTTPError, URLError

from flask import abort, after_this_request, flash, g, redirect, render_template, request, session, url_for
from itsdangerous import BadData, URLSafeSerializer
from psycopg import Error as PostgresError
from waitress import serve

from ai_grouping import settings
from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE, LEGACY_INTERVIEW_PAIRS, event_bout_lineup
from amateur_events import (PACIFIC, REGIONAL_EVENT_ALIASES, brief_submission_cards, cached_amateur_lineup,
                            regional_event, research_bouts)
from fighter_brief_submission import register_brief_submission
from interview_articles import process_articles, queue_article, timestamp
from interview_desk import card_dashboard, recorded_time, time_label
from interview_storage import (Interview, InterviewStore, MAX_STANDALONE_MINUTES, STANDALONE_SLUG,
                               preview_storage_settings, reserved_fighter_spots)
from local_interview_store import LocalInterviewStore
from interview_voice import VOICE_LIMIT_SECONDS, build_promoter_briefing, create_voice_session, hang_up
from regional_discussion import (MONDAY_FINISH_SLUG, STORAGE_ERRORS, comment_boundary, discussion_page,
                                 interview_thread_key)
from regional_operations import register_operations
from desk_research import register_invite_controls, register_owner_brief_editor, register_owner_research
from desk_staff import authenticate_staff, configured_staff, credential_version
from desk_records import register_records_desk
from desk_outreach import lineup_request_status, register_outreach_desk
from outreach_api import register_outreach_api
from desk_fighters import register_fighters_desk
from brief_assignments import outreach_events
from fighter_brief_api import confirmed_opponents, register_fighter_brief_api
from nationwide_store import DISCOVERY_DAYS, EDITORIAL_DAYS, OUTREACH_LEAD_DAYS, verified_lineup
from fighter_outreach_store import FighterOutreachStore
from regional_editorial import public_articles, register_local_editorial, without_sources
from regional_features import STATE_FEATURES
from regional_spotlight import register_spotlight_desk
from regional_share_kit import share_kit_copy
from regional_desk_cards import LocalCards, register_card_controls
from regional_polls import matchup_for
from regional_metrics import regional_coverage_stats

DEMO_PASSCODE = 'frank-preview'
INVITES_PER_CARD = 6
MODERATION_PAGE_SIZE = 50
PROMOTER_CALL_LENGTHS = ('5', '6', '7', '10')
# Outside both the legacy roster indices and the hashed matchup slot range.
PROMOTER_NUMBER = 1 << 130
COACH_NUMBER = PROMOTER_NUMBER + 1
STANDALONE_NUMBER = PROMOTER_NUMBER + 2
DEMO_NUMBER = PROMOTER_NUMBER + 3
DEMO_MINUTES = 2
DEMO_MEMORY_LIMIT = 8000


def card_promoters(entries):
    return [item for item in entries.values() if item.interview_kind == 'promoter']


def promoter_name_key(name):
    return ' '.join(normalize('NFKC', name).split()).casefold()


def interview_article_key(item):
    name = re.sub('[^a-z0-9]+', '-', item.participant_name.lower()).strip('-') or 'fighter'
    return f"{name}-{interview_thread_key(item).split(':')[1][:24]}"


def fighter_pair_guard(fighter, opponent):
    return hashlib.sha256(json.dumps([fighter, opponent]).encode()).hexdigest()


PRIVATE_ENDPOINTS = {
    'interview_login', 'interview_logout', 'interview_desk', 'interview_invites',
    'interview_accept', 'record_demo_open', 'interview_questions', 'interview_checkpoint', 'interview_voice_session',
    'interview_thanks', 'interview_demo_thanks', 'interview_review', 'fighter_briefs_submission', 'fighter_outreach',
    'event_comment_queue', 'review_event_comment',
    'desk_articles', 'desk_article_new', 'desk_article_edit', 'desk_article_preview',
}

TRANSCRIPT_ENDPOINTS = {'interview_questions', 'interview_checkpoint'}


def submitted_transcript(item):
    if not item.voice_session_id:
        abort(409)
    participant = item.speaker
    character_limit = 24_000
    if item.interview_kind == 'standalone':
        # Allow both speakers' words throughout longer calls. Short interviews keep the existing allowance.
        character_limit = max(character_limit, 2_400 * min(item.interview_minutes, MAX_STANDALONE_MINUTES))
    try:
        turns = json.loads(request.form.get('transcript', ''))
    except (ValueError, RecursionError):
        abort(400)
    if not isinstance(turns, list) or not 0 < len(turns) <= 24000:
        abort(400)
    characters = 0
    for turn in turns:
        if (not isinstance(turn, list) or len(turn) != 2 or turn[0] not in (participant, 'Interviewer')
                or not isinstance(turn[1], str) or not turn[1].strip()):
            abort(400)
        characters += len(turn[1])
    if characters > character_limit or not any(role == participant for role, _ in turns):
        abort(400)
    sequence = request.form.get('sequence')
    if not sequence and request.endpoint == 'interview_questions':
        return turns, 0  # Includes final forms from calls started before incremental saving.
    if not re.fullmatch('[1-9][0-9]{0,9}', sequence or ''):
        abort(400)
    return turns, int(sequence)


def preserves_saved_words(saved, incoming):
    # An overlapping turn can change where a line breaks. Compare the accumulated
    # words on each speaker's own channel without treating a new break as an edit.
    def speech(turns, role):
        return ''.join(line for speaker, line in turns if speaker == role)
    return all(speech(incoming, role).startswith(speech(saved, role)) for role in {who for who, _ in saved})


def store_transcript(item, turns, sequence):
    if item.transcript_sequence:
        if sequence <= item.transcript_sequence:
            if turns != item.transcript:
                abort(409, 'A newer or different transcript has already been saved.')
            return
        if not preserves_saved_words(item.transcript, turns):
            abort(409, 'This update is missing words that were already saved.')
    item.transcript = turns
    item.transcript_sequence = sequence


def create_preview_app(db_file=None, database_url=None, *, local_interview_db=None):
    from app import create_app

    local_store = None
    cookie_name = 'hotdog_interview_session'
    if local_interview_db is not None:
        if database_url:
            raise ValueError('Choose one interview storage backend for this preview.')
        local_path = Path(local_interview_db).resolve()
        db_file = Path(db_file or Path(__file__).with_name('news.db')).resolve()
        if local_path == db_file:
            raise ValueError('Use a separate database for private interview records.')
        local_store = LocalInterviewStore(local_path, COVERAGE)
        database_url, session_key = '', local_store.signing_key
        cookie_name = 'hotdog_local_desk_' + hashlib.sha256(str(local_path).encode()).hexdigest()[:12]
    else:
        configured_url, session_key = preview_storage_settings()
        database_url = configured_url if database_url is None else database_url
    if database_url and not session_key:
        raise RuntimeError('INTERVIEW_SESSION_KEY is required for the Postgres Interview Desk.')
    app = create_app(db_file, discussion_database_url=database_url, nationwide_preview=True)
    app.config.update(INTERVIEW_PREVIEW=True, TEMPLATES_AUTO_RELOAD=True,
                      INTERVIEW_PERSISTENT=bool(local_store or database_url), SESSION_COOKIE_NAME=cookie_name,
                      LOCAL_INTERVIEW_SQLITE=local_store is not None,
                      SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=65536)
    app.secret_key = session_key if local_store or database_url else token_urlsafe(32)
    owner_hash = hashlib.sha256(DEMO_PASSCODE.encode()).hexdigest()
    register_interview_desk(app, database_url, owner_hash, preview=True, local_store=local_store)
    return app


def enable_production_interview_desk(app):
    database_url = os.getenv('INTERVIEW_DATABASE_URL', '')
    session_key = os.getenv('INTERVIEW_SESSION_KEY', '')
    owner_hash = os.getenv('INTERVIEW_OWNER_KEY_HASH', '')
    if not (database_url and len(session_key) >= 32 and re.fullmatch('[a-f0-9]{64}', owner_hash)):
        return
    app.secret_key = session_key
    app.config.update(INTERVIEW_PERSISTENT=True, SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_NAME='__Host-hotdog_interviews', SESSION_COOKIE_PATH='/',
                      SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(days=7))
    register_interview_desk(app, database_url, owner_hash)


def schedule_voice_cutoffs(app, scheduler):
    if cleanup := app.extensions.get('end_overdue_voice_sessions'):
        scheduler.add_job(cleanup, 'interval', seconds=15, next_run_time=datetime.now(timezone.utc),
                          max_instances=1, coalesce=True)


def register_interview_desk(app, database_url, owner_hash, preview=False, local_store=None):
    app.config['INTERVIEW_DESK_ENABLED'] = True
    staff = configured_staff()
    app.config['INTERVIEW_NAMED_LOGIN'] = bool(staff)
    api_key, default_article_model = settings()
    auto_articles = not preview and os.getenv('INTERVIEW_AUTO_PUBLISH', '1') == '1'
    owner_template = 'local_desk.html'
    local_cards = LocalCards(app.config['DB_FILE']) if preview else None
    if local_cards:
        app.extensions['local_regional_cards'] = local_cards

    def live_cards():
        if 'interview_catalog' not in g:
            g.interview_catalog = brief_submission_cards(app.config['DB_FILE'], include_unconfirmed=True)
        return g.interview_catalog

    def publication_event(slug):
        event = regional_event(app.config['DB_FILE'], slug)
        if event:
            lineup = cached_amateur_lineup(app.config['DB_FILE'], slug)
            return dict(event, bouts=research_bouts(event, lineup))

    def desk_event(slug):
        if local_cards:
            return local_cards.event(slug)
        return publication_event(slug) or abort(404)

    @lru_cache(maxsize=1)
    def store():
        return local_store if local_store is not None else InterviewStore(database_url, COVERAGE)

    def end_due_voice(slug, fighter, opponent, provider_id):
        pair = fighter, opponent
        try:
            with store().card(slug, write=True) as entries:
                item = entries.get(pair)
                now = time()
                if (not item or item.voice_session_id != provider_id or
                        item.voice_hangup_at is None or item.voice_hangup_at > now):
                    return
                # The timer and replacement processes share this retry window. The provider call is outside the lock.
                item.voice_hangup_at = now + 30
        except STORAGE_ERRORS:
            # The original timer still knows which call to end if storage goes offline at its deadline.
            hang_up(api_key, provider_id)
            raise
        if hang_up(api_key, provider_id):
            with store().card(slug, write=True) as entries:
                item = entries.get(pair)
                if item and item.voice_session_id == provider_id:
                    item.voice_hangup_at = None
                    if item.interview_kind == 'demo' and item.status == 'In progress':
                        item.status = 'Demo ended'

    def end_overdue_voice_sessions():
        for job in store().due_voice_sessions(time()):
            end_due_voice(*job)

    def schedule_voice_hangup(delay, slug, pair, provider_id):
        timer = Timer(delay, end_due_voice, args=(slug, *pair, provider_id))
        timer.daemon = True
        timer.start()

    if api_key:
        app.extensions['end_overdue_voice_sessions'] = end_overdue_voice_sessions

    if auto_articles:
        def publish_scheduled_interviews():
            with app.app_context():
                process_articles(store(), api_key, os.getenv('INTERVIEW_ARTICLE_MODEL', default_article_model),
                                 publication_event, app.logger)

        app.extensions['publish_scheduled_interviews'] = publish_scheduled_interviews

    upload_key = os.getenv('DOT_BRIEF_UPLOAD_KEY', '')
    upload_hash = os.getenv('DOT_BRIEF_UPLOAD_KEY_HASH', '')
    if preview and len(upload_key) >= 24:
        upload_hash = hashlib.sha256(upload_key.encode()).hexdigest()
    if re.fullmatch('[a-f0-9]{64}', upload_hash) and upload_hash != owner_hash:
        if preview:
            register_brief_submission(app, local_cards.catalog, store, upload_hash, desk_event)
        else:
            register_brief_submission(app, lambda: {slug: card for slug, card in live_cards().items() if card['bouts']},
                                      store, upload_hash)

    def voice_form_signer(csrf):
        return URLSafeSerializer(app.secret_key, salt='hotdog-voice-form:' + csrf)

    @app.before_request
    def protect_interview_requests():
        if preview and (request.remote_addr != '127.0.0.1'
                        or request.host.split(':', 1)[0] not in ('localhost', '127.0.0.1')):
            abort(403)
        g.private_interview_page = request.endpoint in PRIVATE_ENDPOINTS or request.path.startswith('/interview-desk/')
        if g.private_interview_page:
            request.max_content_length = 65536
            if request.endpoint in TRANSCRIPT_ENDPOINTS:
                # Allow for Unicode, turn labels, JSON escaping and form encoding.
                # submitted_transcript checks the decoded text against the claimed invite's own duration.
                request.max_content_length = request.max_form_memory_size = 8 * 1024 * 1024
        if request.method == 'POST' and g.private_interview_page:
            csrf = session.get('csrf')
            if not csrf:
                abort(400)
            supplied = request.form.get('csrf', '')
            if request.endpoint in TRANSCRIPT_ENDPOINTS or request.endpoint == 'interview_voice_session':
                if not compare_digest(csrf.encode(), supplied.encode()):
                    try:
                        g.voice_form_claim = voice_form_signer(csrf).loads(supplied)
                    except BadData:
                        abort(400)
                    return
                if request.endpoint == 'interview_checkpoint':
                    abort(400)
                # Forms opened before per-interview tokens may still finish their original interview.
                claim = session.get('fighter_interview')
                if claim and session.get('first_interview_nonce', claim[-1]) != claim[-1]:
                    abort(409, 'This interview form is out of date. Open your current interview page.')
            elif not compare_digest(csrf.encode(), supplied.encode()):
                abort(400)

    @app.after_request
    def private_interview_headers(response):
        if preview or g.get('private_interview_page'):
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            response.headers['X-Robots-Tag'] = 'noindex'
            response.headers['X-Frame-Options'] = 'DENY'
        return response

    @app.errorhandler(PostgresError)
    def interview_storage_unavailable(error):
        app.logger.warning('Interview storage unavailable (%s)', type(error).__name__)
        return 'Interview storage is temporarily unavailable. Please try again shortly.', 503

    if local_store is not None:
        app.register_error_handler(sqlite3.Error, interview_storage_unavailable)

    @app.context_processor
    def preview_context():
        return {'csrf': lambda: session.setdefault('csrf', token_urlsafe(24)),
                'published_interviews': published,
                'interview_invite_url': interview_invite_url, 'interview_article_key': interview_article_key,
                'fighter_pair_guard': fighter_pair_guard}

    def publications(slug=None):
        try:
            if slug and request.endpoint in ('amateur_event_page', 'submit_event_comment'):
                return store().publications(slug, with_corners=True)
            return store().publications(slug)
        except STORAGE_ERRORS as error:
            if request.endpoint in ('amateur', 'regional_state', 'amateur_event_page', 'submit_event_comment', 'friday_fight_sheet'):
                app.logger.warning('Published interviews unavailable (%s)', type(error).__name__)
                return []
            raise

    def published(slug):
        if 'desk_publications' not in g:
            g.desk_publications = {}
        if slug not in g.desk_publications:
            g.desk_publications[slug] = [item for _, item in publications(slug)]
        return g.desk_publications[slug]

    if preview and not database_url:
        app.extensions['local_published_interviews'] = published

    def regional_interview_feed():
        for slug, item in publications():
            key = interview_article_key(item)
            body = without_sources(item.body or '')
            lead = next((p for p in body.splitlines() if p.strip() and not p.startswith('## ')), '')
            story = dict(event_slug=slug, story_slug=key.rsplit('-', 1)[-1], title=item.title,
                         kind=item.article_kind, interview=True, summary=shorten(lead, width=200, placeholder='…'),
                         published_on=item.published_on.isoformat() if item.published_on else None,
                         published_at=item.published_at or '', path=url_for('preview_interview_article', slug=slug, key=key))
            if slug == STANDALONE_SLUG:
                story.update(coverage_sport=item.sport, coverage_state=item.coverage_state,
                             guest=item.participant_name, role=item.guest_role)
            yield story

    app.extensions['regional_interview_feed'] = regional_interview_feed

    def desk_redirect(slug):
        if slug == STANDALONE_SLUG:
            return redirect(url_for('standalone_desk'))
        return redirect(url_for('interview_desk', event=slug))

    def owner_signed_in():
        if session.get('interview_owner', 0) <= time():
            return False
        name = session.get('desk_staff')
        if name is None:
            return True
        password_hash = staff.get(name)
        return bool(password_hash and compare_digest(
            session.get('desk_staff_version', ''), credential_version(password_hash)))

    def require_owner():
        if not owner_signed_in():
            abort(403)

    register_spotlight_desk(app, owner_signed_in)
    from matchup_videos import register_video_desk
    register_video_desk(app, require_owner)
    get_cards = local_cards.catalog if preview else live_cards

    def get_interviews():
        return store().desk_interviews()

    register_records_desk(app, owner_signed_in, get_cards, get_interviews)
    from email_activity import register_email_activity
    register_email_activity(app, owner_signed_in)
    workspace_overview = register_outreach_desk(app, owner_signed_in, get_cards, get_interviews)

    def assignment_leads():
        today = datetime.now(PACIFIC).date()
        now = int(time())
        leads = []
        nationwide = app.extensions.get('nationwide')
        if nationwide:
            with nationwide.transaction() as db:
                requests_by_card = {slug: (sent, received) for slug, sent, received in db(
                    'SELECT slug,last_sent,received FROM nationwide_lineup_requests')}
                drafts_by_card = dict(db('SELECT slug,gmail_draft_id FROM nationwide_lineup_drafts'))
                rows = db('''SELECT c.slug,c.payload,c.status,d.first_seen,o.email IS NOT NULL,
                                    c.story IS NOT NULL OR EXISTS (
                                        SELECT 1 FROM nationwide_features f WHERE f.event_slug=c.slug AND f.visible=1
                                    ), l.lineup,c.state,c.sport
                             FROM nationwide_cards c
                             LEFT JOIN nationwide_discovered d ON d.slug=c.slug
                             LEFT JOIN nationwide_outreach o ON o.slug=c.slug
                             LEFT JOIN nationwide_lineups l ON l.slug=c.slug AND l.fingerprint=c.fingerprint
                             WHERE c.day BETWEEN ? AND ? AND c.status!='cancelled'
                             ORDER BY c.day,c.state,c.slug''',
                          ((today + timedelta(days=OUTREACH_LEAD_DAYS)).isoformat(),
                           (today + timedelta(days=DISCOVERY_DAYS)).isoformat())).fetchall()
            # Batch the local fallback instead of reopening SQLite for every unannounced lineup.
            with closing(sqlite3.connect(app.config['DB_FILE'], timeout=8)) as conn:
                cached = dict(conn.execute('''SELECT slug, bouts_json FROM amateur_bout_lineups
                    WHERE slug IN (SELECT value FROM json_each(?))''', (json.dumps([row[0] for row in rows]),)))
            for slug, raw, status, found, contact, published, lineup, state, sport in rows:
                card = json.loads(raw)
                if not card.get('calendar_visible', True) or card.get('duplicate_of'):
                    continue
                event = COVERAGE.get(slug, {})
                bouts = (verified_lineup(lineup, state, sport) if lineup is not None
                         else json.loads(cached[slug]) if cached.get(slug) else None)
                if event.get('replace_imported_card'):
                    bouts = None
                if local_cards and (override := local_cards.lineup(slug)) is not None:
                    bouts = override
                pairs = [(fighter, opponent) for red, blue, *_ in research_bouts(event, bouts)
                         for fighter, opponent in ((red, blue), (blue, red))]
                confirmed = confirmed_opponents(pairs, event.get('research_holds', ()))
                days = (datetime.fromisoformat(card['date']).date() - today).days
                leads.append(dict(slug=slug, title=card['name'], state=state, sport=sport, days=days,
                                  day=card['date'], new=bool(found and found >= time() - 86400),
                                  contact=contact, venue=card.get('venue') or '',
                                  covered=published or status == 'covered' or bool(ARTICLES_BY_EVENT.get(slug)),
                                  bouts=len(confirmed) // 2))
            leads = list(outreach_events(leads))
            for row in leads:
                aliases = [row['slug'], *(other['slug'] for other in row['other_listings'])]
                tracked = next((slug for slug in aliases if slug in requests_by_card), None)
                drafting = next((slug for slug in aliases if slug in drafts_by_card), None)
                request_slug = tracked or drafting or row['contact'] or row['slug']
                sent, received = requests_by_card.get(request_slug, (None, None))
                status = lineup_request_status(sent, received, now)
                if drafting and not (sent or received):
                    status = 'Gmail draft ready' if drafts_by_card[drafting] else 'Draft pending'
                row.update(request_slug=request_slug, request_status=status, has_request=bool(sent or received or drafting))
        return leads

    register_outreach_api(app, assignment_leads)

    @app.get('/interview-desk/assignments')
    def desk_assignments():
        require_owner()
        sort_defaults = {'title': 'asc', 'days': 'asc', 'bouts': 'desc', 'covered': 'asc', 'contact': 'desc'}
        sort_by = request.args.get('sort', 'days')
        if sort_by not in sort_defaults:
            sort_by = 'days'
        direction = request.args.get('direction')
        if direction not in ('asc', 'desc'):
            direction = sort_defaults[sort_by]
        lineup_filter = request.args.get('lineup', '')
        if lineup_filter not in ('confirmed', 'pending'):
            lineup_filter = ''
        nationwide = app.extensions.get('nationwide')
        leads = assignment_leads()
        if lineup_filter == 'confirmed':
            leads = [row for row in leads if row['bouts']]
        elif lineup_filter == 'pending':
            leads = [row for row in leads if not row['bouts']]
        leads.sort(key=lambda row: row['title'].casefold() if sort_by == 'title'
                   else bool(row['contact']) if sort_by == 'contact' else row[sort_by],
                   reverse=direction == 'desc')
        return render_template('local_desk.html', view='assignments', totals=store().brief_assignment_totals(),
                               outreach=[row for row in leads if row['days'] <= EDITORIAL_DAYS],
                               advance=[row for row in leads if row['days'] > EDITORIAL_DAYS],
                               sort_by=sort_by, direction=direction, sort_defaults=sort_defaults, lineup_filter=lineup_filter,
                               connected=bool(nationwide))

    @app.get('/interview-desk/nationwide')
    def nationwide_status():
        require_owner()
        nationwide = app.extensions.get('nationwide')
        if not nationwide:
            abort(404)
        today = datetime.now(PACIFIC).date()
        with nationwide.transaction() as db:
            window = (today.isoformat(), (today + timedelta(days=DISCOVERY_DAYS)).isoformat())
            counts = db('''SELECT state,sport,status,COUNT(*) FROM nationwide_cards
                WHERE day>=? AND day<=? GROUP BY state,sport,status ORDER BY state,sport,status''',
                window).fetchall()
            cards = db('''SELECT slug,state,sport,payload FROM nationwide_cards
                WHERE day>=? AND day<=? AND status!='cancelled' ''', window).fetchall()
            last_scan = db('''SELECT started,finished,sources,failed FROM nationwide_scan_runs
                              ORDER BY started DESC LIMIT 1''').fetchone()
            retries = db('SELECT COUNT(*) FROM nationwide_scan_retries').fetchone()[0]
            usage = db('SELECT month,reserved FROM nationwide_api_budget ORDER BY month DESC LIMIT 1').fetchone()
            outreach = db('''SELECT COUNT(*),COUNT(claimed),COUNT(sent) FROM nationwide_outreach''').fetchone()
        scans = [(source, datetime.fromtimestamp(checked, timezone.utc), status, count)
                 for source, checked, status, count in nationwide.scans()
                 if not last_scan or checked >= last_scan[0] or source.endswith(': MMA web search')]
        state_counts = {code: {'mma': 0, 'boxing': 0} for code in app.jinja_env.globals['regional_state_names']}
        for slug, state, sport, payload in cards:
            if slug not in REGIONAL_EVENT_ALIASES and json.loads(payload).get('calendar_visible', True):
                state_counts[state][sport] += 1
        missing = {sport: sorted(state for state, totals in state_counts.items() if not totals[sport])
                   for sport in ('mma', 'boxing')}
        return render_template('nationwide_status.html', scans=scans, counts=counts, usage=usage,
                               state_counts=state_counts, missing=missing, outreach=outreach, retries=retries,
                               last_scan=last_scan, horizon=DISCOVERY_DAYS,
                               scanned_at=datetime.fromtimestamp(last_scan[1], PACIFIC) if last_scan else None)

    @app.get('/interview-desk/<slug>/share-kit/<key>')
    def interview_share_kit(slug, key):
        require_owner()
        event = regional_event(app.config['DB_FILE'], slug) or abort(404)
        with store().card(slug) as entries:
            item = next((row for row in entries.values()
                         if row.status == 'Published' and interview_article_key(row) == key), None)
            if item is None:
                abort(404)
            kit = share_kit_copy(item, event['title'])
        return render_template('interview_share_kit.html', slug=slug, key=key, event_title=event['title'],
                               article_path=url_for('preview_interview_article', slug=slug, key=key), kit=kit)

    # Local desk extensions use the same owner session and CSRF checks as the original routes.
    def regional_limits(slug):
        return app.extensions['desk_limits'](slug) if preview else {
            'slots': INVITES_PER_CARD, 'minutes': VOICE_LIMIT_SECONDS // 60, 'paused': False}

    if preview:
        register_local_editorial(app, require_owner, regional_event)
        register_card_controls(app, local_cards, require_owner)

    def claimed_bout():
        claim = g.get('voice_form_claim') or session.get('fighter_interview')
        if not claim or len(claim) != 4:
            abort(403)
        return claim

    def current_interview(entries, fighter, opponent, nonce, *, allow_submitted=False):
        item = entries.get((fighter, opponent))
        statuses = ('In progress', 'Draft ready', 'Published') if allow_submitted else ('In progress',)
        if item and allow_submitted and item.interview_kind == 'demo':
            statuses = ('In progress', 'Demo ended', 'Demo interrupted', 'Demo complete')
        if item is None or item.nonce != nonce or item.expired or item.status not in statuses:
            abort(410)
        return item

    def invite_token(slug, item):
        # Reusable demo links retain their identity while each call gets a fresh claim.
        identity = json.dumps([slug, *item.storage_pair,
                               item.guest_id if item.demo_reusable else item.nonce]).encode()
        return hmac.new(app.secret_key.encode(), identity, 'sha256').hexdigest()

    def browser_proof(item):
        # Only the browser holding the signed guest session can reopen this invite.
        return hmac.new(session['csrf'].encode(), item.nonce.encode(), 'sha256').hexdigest()

    def invite_recipient(slug, entries, pair, token, *, guest_kind, recover=False):
        candidates = (entry for entry in entries.values() if entry.interview_kind == guest_kind) if pair is None else [entries.get(pair)]
        item = next((row for row in candidates if row and
                     compare_digest(invite_token(slug, row).encode(), token.encode())), None)
        if item is None:
            abort(404)
        recoverable = (item.demo_reusable or item.can_release_unstarted
                       if guest_kind == 'demo' else item.transcript_sequence)
        if (recover and item.status == 'In progress' and not item.expired and recoverable
                and session.get('csrf') and compare_digest(item.recovery_browser, browser_proof(item))):
            return item
        if (item.demo_reusable and not item.expired and item.voice_hangup_at is None
                and item.status in ('Demo ended', 'Demo interrupted', 'Demo complete')):
            return item
        if item.status != 'Invited' or item.expired:
            abort(410, 'This invite has been used or has expired.')
        return item

    def interview_invite_url(slug, number, item):
        path = url_for('interview_accept', slug=slug, number=number, token=invite_token(slug, item), _external=preview)
        return path if preview else f'https://hotdogfighting.com{path}'

    def roster(slug, event=None):
        event = event if event is not None else desk_event(slug)
        return [(fighter, opponent) for red, blue, _, _ in event['bouts']
                for fighter, opponent in ((red, blue), (blue, red))]

    def numbered_roster(slug, fighters=None):
        pairs = roster(slug) if fighters is None else fighters
        if preview:
            return local_cards.numbered_roster(slug, pairs)
        # Keep old numerical links. New slots follow the matchup through card reordering.
        legacy = {pair: index for index, pair in enumerate(LEGACY_INTERVIEW_PAIRS.get(slug, ()))}
        numbers = {}
        for pair in pairs:
            number = legacy.get(pair)
            if number is None:
                number = (1 << 128) + int(fighter_pair_guard(*pair)[:32], 16)
            numbers[number] = pair
        return numbers

    def invitable_roster(slug, fighters=None):
        return {number: pair for number, pair in numbered_roster(slug, fighters).items() if matchup_for(*pair)}

    def current_matchup(item, pairs):
        pair = item.fighter, item.opponent
        return pair in pairs and bool(matchup_for(*pair))

    @lru_cache(maxsize=1)
    def fighter_outreach_store():
        database = database_url or (local_store.path if local_store else app.config['DB_FILE'])
        return FighterOutreachStore(database, sqlite=not database_url)

    def active_fighter_invite(slug, pair):
        with store().card(slug) as interviews:
            item = interviews.get(pair)
            if not item or item.interview_kind != 'fighter' or item.status != 'Invited' or item.expired:
                return None
        number = next(iter(numbered_roster(slug, [pair])))
        return interview_invite_url(slug, number, item)

    def fighter_outreach_brief(slug, pair):
        fighter, opponent = pair
        return store().brief_records(slug, opponents={fighter: opponent}).get(fighter)

    def fighter_directory_briefs(slugs):
        return store().desk_briefs(slugs)

    def outreach_brief_edit_url(slug, pair):
        number = next(iter(numbered_roster(slug, [pair])))
        return url_for('desk_fighter_brief', slug=slug, number=number, fighter=pair[0], opponent=pair[1],
                       **{'from': 'outreach'})

    register_invite_controls(app, store, require_owner, invitable_roster)
    register_owner_brief_editor(app, store, desk_event, require_owner, numbered_roster=numbered_roster,
                                pair_guard=fighter_pair_guard)
    register_fighters_desk(app, owner_signed_in, get_cards, roster, get_interviews, fighter_pair_guard,
                           fighter_outreach_store, desk_event, active_fighter_invite, fighter_outreach_brief,
                           fighter_directory_briefs, outreach_brief_edit_url)
    register_fighter_brief_api(app, get_cards, desk_event, roster, store,
                               article_writer_ready=bool(api_key and auto_articles))
    if preview:
        app.config['REGIONAL_CONTROLS'] = True
        register_operations(app, require_owner, desk_event, store, INVITES_PER_CARD, VOICE_LIMIT_SECONDS // 60)
        register_owner_research(app, store, desk_event, roster, require_owner)

    @app.route('/interview-desk/login', methods=['GET', 'POST'])
    def interview_login():
        if request.method == 'POST':
            name = request.form.get('username', '').strip().casefold()
            passcode = request.form.get('passcode', '')
            version = authenticate_staff(staff, name, passcode)
            owner_valid = name in ('', 'owner') and compare_digest(
                owner_hash, hashlib.sha256(passcode.encode()).hexdigest())
            if not (owner_valid or version):
                return render_template(owner_template, view='login', error='The desk sign-in was rejected.'), 401
            session.clear()
            session['interview_owner'] = int(time()) + 8 * 60 * 60
            if version:
                session['desk_staff'] = name
                session['desk_staff_version'] = version
            if request.args.get('next') == 'standalone':
                return redirect(url_for('standalone_desk'))
            if request.args.get('next') == 'spotlight':
                return redirect(url_for('desk_spotlight'))
            if request.args.get('next') == 'records':
                return redirect(url_for('desk_regional_records'))
            if request.args.get('next') == 'assignments':
                return redirect(url_for('desk_assignments'))
            destination = request.args.get('next')
            if destination in ('outreach', 'events', 'promoters', 'fighters', 'interviews', 'coverage'):
                return redirect(url_for('desk_' + destination))
            return redirect(url_for('interview_desk'))
        return render_template(owner_template, view='login')

    @app.post('/interview-desk/logout')
    def interview_logout():
        session.pop('interview_owner', None)
        session.pop('desk_staff', None)
        session.pop('desk_staff_version', None)
        return redirect(url_for('interview_login'))

    def comment_thread_links(comments):
        links = {}
        interview_slugs = {item.event_slug for item in comments if item.thread_key.startswith('interview:')}
        for slug in {item.event_slug for item in comments}:
            if slug == MONDAY_FINISH_SLUG:
                for item in comments:
                    if item.event_slug == slug and item.thread_key.startswith('story:'):
                        week = item.thread_key.removeprefix('story:')
                        links[slug, item.thread_key] = (
                            'The Monday Finish · ' + item.thread_title,
                            url_for('monday_finish', week=week, _anchor='discussion'))
                continue
            if slug in interview_slugs:
                for item in published(slug):
                    links[slug, interview_thread_key(item)] = (
                        item.title, url_for('preview_interview_article', slug=slug, key=interview_article_key(item),
                                            _anchor='discussion'))
            if slug == STANDALONE_SLUG:
                continue
            if feature := STATE_FEATURES.get(slug):
                links[slug, f'story:{slug}'] = (
                    feature['title'], url_for('regional_feature', slug=slug, _anchor='discussion'))
                continue
            card = regional_event(app.config['DB_FILE'], slug)
            if not card:
                continue
            links[slug, ''] = (card['title'], url_for('amateur_event_page', slug=slug, _anchor='discussion'))
            for story_slug, article in card['articles'].items():
                links[slug, 'story:' + story_slug] = (
                    article['title'], url_for('amateur_story', slug=slug, story_slug=story_slug, _anchor='discussion'))
        return links

    def comment_review_position():
        page = request.args.get('page', 1, type=int)
        following = comment_boundary('following')
        preceding = comment_boundary('preceding')
        if not 1 <= page <= 1_000_000 or (following and preceding) or (page > 1 and (following or preceding)):
            abort(404)
        return page, following, preceding

    def moderation_params(page=1, following=None, preceding=None):
        def encode(boundary):
            return f'{boundary[0]}.{boundary[1]}' if boundary else None
        return dict(event=request.args.get('event') if preview else None, page=page if page > 1 else None,
                    following=encode(following), preceding=encode(preceding))

    @app.get('/interview-desk/comments')
    def event_comment_queue():
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        store = app.extensions['regional_discussions']
        page, following, preceding = comment_review_position()
        pending = request.args.get('status') == 'pending'
        scope = request.args.get('event') if preview else None
        card = desk_event(scope) if scope else None
        rows = store.moderation_rows('pending' if pending else 'approved', MODERATION_PAGE_SIZE + 1,
                                     offset=(page - 1) * MODERATION_PAGE_SIZE, slug=scope,
                                     following=following, preceding=preceding)
        if not rows and (page > 1 or following or preceding):
            return redirect(url_for('event_comment_queue', event=scope, status='pending' if pending else None))
        comments = rows[:MODERATION_PAGE_SIZE]
        more = len(rows) > MODERATION_PAGE_SIZE
        if preceding:
            comments.reverse()
        has_previous = more if preceding else bool(following or page > 1)
        has_next = bool(preceding) or more

        def navigation_url(direction, comment):
            boundary = (int(comment.created_at.timestamp()), comment.id)
            return url_for('event_comment_queue', status='pending' if pending else None,
                           **moderation_params(**{direction: boundary}))

        return render_template(owner_template, view='comments',
                               comments=comments, links=comment_thread_links(comments), pending=pending,
                               slug=scope, event=card, position=moderation_params(page, following, preceding),
                               previous_url=navigation_url('preceding', comments[0]) if has_previous else None,
                               next_url=navigation_url('following', comments[-1]) if has_next else None,
                               has_pending=pending or bool(store.pending(limit=1, slug=scope)))

    @app.post('/interview-desk/comments/<int:comment_id>')
    def review_event_comment(comment_id):
        require_owner()
        action = request.form.get('action')
        position = moderation_params(*comment_review_position())
        store = app.extensions['regional_discussions']
        if action == 'remove':
            flash('Comment removed.' if store.remove(comment_id) else 'This comment is no longer published.')
        elif action in ('approve', 'dismiss'):
            if store.moderate(comment_id, action):
                flash('Comment published.' if action == 'approve' else 'Comment dismissed.')
            else:
                flash('That comment is no longer awaiting review.')
        else:
            abort(400)
        return redirect(url_for('event_comment_queue', status='pending' if action != 'remove' else None,
                                **position), code=303)

    @app.get('/interview-desk/events/<event_slug>', endpoint='desk_event_workspace')
    @app.get('/interview-desk')
    def interview_desk(event_slug=None):
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        slug = event_slug or request.args.get('event')
        if not slug:
            return workspace_overview()
        events = get_cards()
        if slug == STANDALONE_SLUG:
            return redirect(url_for('standalone_desk'))
        event = desk_event(slug)
        fighters = roster(slug, event)
        numbers = numbered_roster(slug, fighters)
        if target := request.args.get('matchup'):
            number = next((number for number, pair in numbers.items()
                           if target == fighter_pair_guard(*pair) and matchup_for(*pair)), None)
            if number is None:
                flash('This matchup is no longer on the confirmed roster.')
            return redirect(url_for('desk_event_workspace', event_slug=slug,
                                    _anchor=f'fighter-{number}' if number is not None else 'fighters'))
        limits = regional_limits(slug)
        with store().card(slug) as interviews:
            entries = {number: interviews[bout] for number, bout in numbers.items() if bout in interviews}
            previous_articles = {}
            if not preview:
                current_pairs = set(fighters)
                previous = sorted(pair for pair, item in interviews.items() if item.interview_kind == 'fighter'
                                  and item.status in ('Draft ready', 'Published') and pair not in current_pairs)
                previous_articles = {number: interviews[pair] for number, pair in numbered_roster(slug, previous).items()}
            promoters = sorted(card_promoters(interviews), key=lambda row: row.invited_at or '', reverse=True)
            demos = sorted((item for item in interviews.values() if item.interview_kind == 'demo'),
                           key=lambda row: row.invited_at or '', reverse=True)
            coaches = sorted((item for item in interviews.values() if item.interview_kind == 'coach'),
                             key=lambda row: row.invited_at or '', reverse=True)
            submitted_articles = sorted((item for item in interviews.values() if item.submitted_by),
                                        key=lambda row: row.drafted_at or '', reverse=True)
            used = reserved_fighter_spots(interviews)
            batch = [(number, entries[number]) for number in session.get('invite_batch', {}).get(slug, [])
                     if number in entries and matchup_for(*numbers[number])
                     and entries[number].status == 'Invited' and not entries[number].expired]
        briefs = store().brief_records(slug, opponents=dict(fighters))
        try:
            community = app.extensions['regional_discussions'].card_summary(slug)
        except STORAGE_ERRORS as error:
            app.logger.warning('Desk community totals unavailable (%s)', type(error).__name__)
            community = (None, None, [])
        desk = card_dashboard(slug, event, fighters, interviews, briefs,
                             public_articles(slug), community, limit=limits['slots'],
                             voice_configured=bool(api_key), voice_minutes=limits['minutes'], numbers=numbers,
                             brief_upload_enabled='fighter_briefs_submission' in app.view_functions,
                             article_key=interview_article_key)
        desk['voice_paused'] = limits['paused']
        return render_template('local_desk.html', view='desk', events=events, desk=desk,
                               event=event, slug=slug, fighters=fighters,
                               entries=entries, previous_articles=previous_articles, used=used,
                               limit=limits['slots'], batch=batch,
                               matched_brief_count=len(briefs), brief_records=briefs, fighter_numbers=numbers,
                               contributors=store().brief_contributors(slug),
                               promoters=promoters, promoter_number=PROMOTER_NUMBER,
                               demos=demos, demo_number=DEMO_NUMBER,
                               demo_open_label=lambda value: time_label(recorded_time(value)),
                               coaches=coaches, coach_number=COACH_NUMBER,
                               submitted_articles=submitted_articles, standalone_number=STANDALONE_NUMBER,
                               promoter_call_lengths=PROMOTER_CALL_LENGTHS)

    @app.get('/interview-desk/analytics')
    def desk_analytics():
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        sport = request.args.get('sport')
        if sport not in (None, 'mma', 'boxing'):
            abort(404)
        if nationwide := app.extensions.get('nationwide'):
            g.nationwide_cards = nationwide.cards()
            g.nationwide_lineups = nationwide.lineups()
            g.nationwide_articles = nationwide.articles()
        slugs = set(live_cards())
        if local_cards:
            slugs.update(local_cards.catalog())
        totals, states = regional_coverage_stats(app.config['DB_FILE'], slugs, datetime.now(timezone.utc), sport)
        return render_template('local_desk.html', view='analytics', totals=totals, states=states, sport=sport)

    @app.route('/interview-desk/standalone', methods=['GET', 'POST'])
    def standalone_desk():
        if request.method == 'GET' and not owner_signed_in():
            return redirect(url_for('interview_login', next='standalone'))
        require_owner()
        writing = request.method == 'POST'
        form_id = request.form.get('request_id', '') if writing else token_urlsafe(24)
        fields = {key: ' '.join(request.form.get(key, '').split()) for key in ('name', 'guest_role', 'topic', 'sport')}
        fields['minutes'] = request.form.get('minutes', '5').strip()
        # Older open forms omitted the state and published in California.
        fields['state'] = request.form.get('state', 'ca' if writing else '').strip().lower()
        error = ''
        with store().card(STANDALONE_SLUG, write=writing) as entries:
            if writing:
                if not re.fullmatch(r'[A-Za-z0-9_-]{32}', form_id):
                    abort(400)
                if not (re.fullmatch(r'[0-9]{1,3}', fields['minutes']) and
                        1 <= int(fields['minutes']) <= MAX_STANDALONE_MINUTES):
                    error = f'Choose an interview length between 1 and {MAX_STANDALONE_MINUTES} whole minutes.'
                elif fields['state'] not in app.jinja_env.globals['regional_state_names']:
                    error = 'Choose a state for the published interview.'
                elif not (0 < len(fields['name']) <= 100 and len(fields['guest_role']) <= 100 and
                        0 < len(fields['topic']) <= 600 and fields['sport'] in ('mma', 'boxing')
                        and all(value.isprintable() for value in fields.values() if value)):
                    error = 'Enter a guest name, an interview topic and a Regional sport within the displayed limits.'
                else:
                    item = Interview(fields['name'], '', interview_kind='standalone', guest_id=form_id,
                                     topic=fields['topic'], sport=fields['sport'], guest_role=fields['guest_role'],
                                     coverage_state=fields['state'], interview_minutes=int(fields['minutes']),
                                     invited_at=datetime.now(timezone.utc).isoformat())
                    existing = entries.setdefault(item.storage_pair, item)
                    if (existing.fighter, existing.guest_role, existing.topic, existing.sport,
                        existing.coverage_state, existing.interview_minutes) != (
                            item.fighter, item.guest_role, item.topic, item.sport, item.coverage_state, item.interview_minutes):
                        abort(409, 'This form has already been used. Reopen the desk to create a new invitation.')
                    flash(f'Private invite created for {item.fighter}.')
                    return redirect(url_for('standalone_desk', _anchor='guest-' + form_id), code=303)
            guests = sorted((row for row in entries.values() if row.interview_kind == 'standalone'),
                            key=lambda row: row.invited_at or row.drafted_at or '', reverse=True)
        return render_template('local_desk.html', view='standalone', guests=guests, fields=fields,
                               form_id=form_id, error=error, standalone_number=STANDALONE_NUMBER,
                               max_minutes=MAX_STANDALONE_MINUTES), 422 if error else 200

    @app.post('/interview-desk/<slug>/coach-invite')
    def coach_invite(slug):
        require_owner()
        name = normalize('NFC', request.form.get('name', '').strip())
        if not name or len(name) > 100 or not name.isprintable():
            abort(400, 'Enter the coach’s name.')
        number = request.form.get('fighter', type=int)
        pair = invitable_roster(slug).get(number)
        if not pair or request.form.get('pair') != fighter_pair_guard(*pair):
            abort(409, 'The matchup changed. Reopen the current lineup before creating the coach invite.')
        item = Interview(*pair, interview_kind='coach', coach_name=' '.join(name.split()),
                         invited_at=datetime.now(timezone.utc).isoformat())
        with store().card(slug, write=True) as entries:
            existing = entries.get(item.storage_pair)
            if existing and not existing.expired:
                item = existing
                flash(f'{item.coach_name} already has an interview for this matchup.')
            elif reserved_fighter_spots(entries) >= regional_limits(slug)['slots']:
                flash('All interview spots on this card are reserved.')
                return desk_redirect(slug)
            else:
                entries[item.storage_pair] = item
        return redirect(url_for('interview_desk', event=slug, _anchor='coach-' + interview_article_key(item)), code=303)

    @app.post('/interview-desk/<slug>/promoter-invite')
    def promoter_invite(slug):
        require_owner()
        desk_event(slug)
        name = normalize('NFC', request.form.get('name', '').strip())
        minutes = request.form.get('minutes', '6')
        if not name or not name.isprintable() or len(name) > 100 or minutes not in PROMOTER_CALL_LENGTHS:
            abort(400, 'Enter the promoter’s name and select one of the available call lengths.')
        name = ' '.join(name.split())
        name_key = promoter_name_key(name)
        with store().card(slug, write=True) as entries:
            matches = [row for row in card_promoters(entries) if promoter_name_key(row.fighter) == name_key]
            existing = next((row for row in matches if not row.expired), None)
            if existing:
                flash(f'{existing.fighter} already has an interview on this card.')
            else:
                if matches:
                    # Renew the same stored identity, including names entered before normalization.
                    name = max(matches, key=lambda row: row.invited_at or '').fighter
                entries[name, ''] = Interview(name, '', interview_kind='promoter', interview_minutes=int(minutes),
                                              invited_at=datetime.now(timezone.utc).isoformat())
        return desk_redirect(slug)

    @app.post('/interview-desk/<slug>/demo-invite')
    def demo_invite(slug):
        require_owner()
        desk_event(slug)
        name = normalize('NFC', request.form.get('name', '').strip())
        if not name or not name.isprintable() or len(name) > 100:
            abort(400, 'Enter the demo guest’s name.')
        name = ' '.join(name.split())
        name_key = promoter_name_key(name)
        reusable = request.form.get('reusable') == 'yes'
        with store().card(slug, write=True) as entries:
            item = next((row for row in entries.values() if row.interview_kind == 'demo'
                         and row.demo_reusable == reusable
                         and (reusable or row.status == 'Invited') and not row.expired
                         and promoter_name_key(row.participant_name) == name_key), None)
            if item is None:
                item = Interview(name, '', interview_kind='demo', interview_minutes=DEMO_MINUTES,
                                 guest_id=token_urlsafe(24), invited_at=datetime.now(timezone.utc).isoformat(),
                                 demo_reusable=reusable)
                entries[item.storage_pair] = item
        return redirect(url_for('interview_desk', event=slug, _anchor='demo-' + item.guest_id), code=303)

    @app.post('/interview-desk/<slug>/demo-invite/<key>/expire')
    def expire_demo_invite(slug, key):
        require_owner()
        desk_event(slug)
        with store().card(slug, write=True) as entries:
            item = entries.get(('', key))
            if not item or item.interview_kind != 'demo':
                abort(404)
            if (item.status != 'Invited' and not item.can_release_unstarted
                    and not (item.demo_reusable and item.status != 'In progress')):
                abort(409, 'This demo invite has already been used.')
            item.revoked_at = item.revoked_at or datetime.now(timezone.utc).isoformat()
        return redirect(url_for('interview_desk', event=slug, _anchor='demo-' + key), code=303)

    @app.post('/interview-desk/<slug>/invites')
    def interview_invites(slug):
        require_owner()
        fighters = invitable_roster(slug)
        try:
            selected = list(dict.fromkeys(map(int, request.form.getlist('fighters') or request.form.getlist('fighter'))))
        except ValueError:
            abort(400)
        if any(number not in fighters for number in selected):
            flash('The lineup changed. Check the current matchups before creating invites.')
            return desk_redirect(slug)
        if not preview and any(
            f'pair-{number}' in request.form and
            request.form[f'pair-{number}'] != fighter_pair_guard(*fighters[number]) for number in selected
        ):
            flash('The lineup changed. Check the current matchups before creating invites.')
            return desk_redirect(slug)
        if not selected:
            flash('Select at least one fighter to create invites.')
            return desk_redirect(slug)
        with store().card(slug, write=True) as entries:
            used = reserved_fighter_spots(entries)
            available = regional_limits(slug)['slots'] - used
            pending = [number for number in selected if fighters[number] not in entries or entries[fighters[number]].expired]
            if len(pending) > available:
                flash(f'This card has {available} interview spots left. Select fewer fighters and try again.')
                return desk_redirect(slug)
            if not pending:
                flash('The selected fighters already have interviews or active invites.')
                return desk_redirect(slug)
            created = datetime.now(timezone.utc).isoformat()
            entries.update((fighters[number], Interview(*fighters[number], invited_at=created)) for number in pending)
        batches = session.get('invite_batch', {})
        batches[slug] = pending
        session['invite_batch'] = batches
        return desk_redirect(slug)

    @app.post('/interview-invite/<slug>/demo/<token>/opened')
    def record_demo_open(slug, token):
        if owner_signed_in():
            return '', 204
        with store().card(slug, write=True) as entries:
            item = invite_recipient(slug, entries, None, token, guest_kind='demo', recover=True)
            now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
            item.demo_first_opened_at = item.demo_first_opened_at or now
            item.demo_last_opened_at = max(item.demo_last_opened_at or now, now)
        return '', 204

    @app.route('/interview-invite/<slug>/<int:number>/<token>', methods=['GET', 'POST'])
    @app.route('/interview-invite/<slug>/promoter/<token>', defaults={'number': PROMOTER_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-invite/<slug>/coach/<token>', defaults={'number': COACH_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-invite/<slug>/demo/<token>', defaults={'number': DEMO_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-invite/standalone/<token>',
               defaults={'slug': STANDALONE_SLUG, 'number': STANDALONE_NUMBER}, methods=['GET', 'POST'])
    def interview_accept(slug, number, token):
        standalone = number == STANDALONE_NUMBER
        if standalone != (slug == STANDALONE_SLUG):
            abort(404)
        event = None if standalone else desk_event(slug)
        is_promoter = number == PROMOTER_NUMBER
        kind = {STANDALONE_NUMBER: 'standalone', PROMOTER_NUMBER: 'promoter', COACH_NUMBER: 'coach',
                DEMO_NUMBER: 'demo'}.get(number, 'fighter')
        roster_pairs = [] if standalone else roster(slug, event)
        accepting = request.method == 'POST' and request.form.get('consent') == 'yes'
        briefing = ''
        if accepting and is_promoter:
            with store().card(slug) as entries:
                invite_recipient(slug, entries, None, token, guest_kind=kind)
            # Read the research before taking the redemption lock. Only current matchups qualify.
            # A research-only outage still allows the interviewer to use the confirmed lineup.
            try:
                briefs = store().brief_records(slug, opponents=dict(roster_pairs))
            except STORAGE_ERRORS as error:
                app.logger.warning('Promoter research unavailable (%s)', type(error).__name__)
                briefs = {}
            briefing = build_promoter_briefing(event, briefs)
        with store().card(slug, write=request.method == 'POST') as entries:
            pair = None
            if kind == 'fighter':
                # The invite still identifies the original guest when that matchup leaves the card.
                saved_pairs = [pair for pair, row in entries.items() if row.interview_kind == 'fighter']
                pair = numbered_roster(slug, saved_pairs).get(number)
                if pair is None:
                    abort(404)
            item = invite_recipient(slug, entries, pair, token, guest_kind=kind, recover=request.method == 'GET')
            if item.status == 'In progress':
                # Only the consenting browser can resume setup or recover an interview.
                session['fighter_interview'] = [slug, *item.storage_pair, item.nonce]
                return redirect(url_for('interview_questions'))
            if kind in ('fighter', 'coach') and not current_matchup(item, roster_pairs):
                abort(404 if kind == 'fighter' else 410, 'The matchup for this interview has changed.')
            if accepting:
                accepted_at = datetime.now(timezone.utc).isoformat(timespec='microseconds')
                if kind == 'demo' and not owner_signed_in() and not item.demo_first_opened_at:
                    item.demo_first_opened_at = item.demo_last_opened_at = accepted_at
                if item.demo_reusable and item.status != 'Invited':
                    if item.transcript:
                        prior_call = '\n'.join(f'{speaker}: {line}' for speaker, line in item.transcript)
                        item.demo_memory = '\n\n'.join(filter(None, (item.demo_memory, prior_call)))[-DEMO_MEMORY_LIMIT:]
                    item.nonce = token_urlsafe(24)
                    item.transcript = []
                    item.transcript_sequence = 0
                    item.voice_start_requested = False
                    item.voice_session_id = ''
                item.promoter_briefing = briefing
                item.status = 'In progress'
                item.consented_at = accepted_at
                item.recovery_browser = browser_proof(item)
                item.auto_publish_consent = kind != 'demo' and auto_articles and request.form.get('publication_notice') == 'auto-v1'
                last_claim = session.get('fighter_interview')
                session.setdefault('first_interview_nonce', last_claim[-1] if last_claim else item.nonce)
                session['fighter_interview'] = [slug, *item.storage_pair, item.nonce]
                return redirect(url_for('interview_questions'))
        return render_template('interview_preview.html', view='invite', item=item, event=event,
                               voice_minutes=item.interview_minutes if kind in ('standalone', 'promoter', 'demo') else regional_limits(slug)['minutes'],
                               auto_articles=auto_articles and kind != 'demo',
                               demo_open_url=url_for('record_demo_open', slug=slug, token=token) if kind == 'demo' else None)

    @app.post('/interview/checkpoint')
    def interview_checkpoint():
        slug, *claim = claimed_bout()
        with store().card(slug, write=True) as entries:
            item = current_interview(entries, *claim)
            if item.interview_kind == 'demo' and not item.demo_reusable:
                abort(409, 'Demos do not save transcripts.')
            turns, sequence = submitted_transcript(item)
            if sequence >= item.transcript_sequence:
                store_transcript(item, turns, sequence)
        return '', 204

    @app.route('/interview', methods=['GET', 'POST'])
    def interview_questions():
        slug, *claim = claimed_bout()
        event = None if slug == STANDALONE_SLUG else desk_event(slug)
        with store().card(slug, write=request.method == 'POST') as entries:
            item = current_interview(entries, *claim, allow_submitted=True)
            demo = item.interview_kind == 'demo'
            if demo and request.method == 'POST':
                if not item.voice_session_id:
                    abort(409, 'Start the demo first.')
                outcome = request.form.get('demo_outcome')
                if outcome not in ('complete', 'interrupted'):
                    abort(400, 'Choose a demo outcome.')
                if item.demo_reusable and request.form.get('transcript'):
                    turns, sequence = submitted_transcript(item)
                    if sequence >= item.transcript_sequence:
                        store_transcript(item, turns, sequence)
                if item.status == 'In progress':
                    item.status = 'Demo complete' if outcome == 'complete' else 'Demo interrupted'
                    if item.voice_hangup_at is not None:
                        item.voice_hangup_at = min(item.voice_hangup_at, time())
                        @after_this_request
                        def close_finished_demo(response):
                            schedule_voice_hangup(0, slug, item.storage_pair, item.voice_session_id)
                            return response
                elif item.status == 'Demo ended' and outcome == 'complete':
                    # The server cutoff may arrive just before the browser's completion report.
                    item.status = 'Demo complete'
                return redirect(url_for('interview_demo_thanks'), code=303)
            if demo and item.status in ('Demo complete', 'Demo interrupted'):
                return redirect(url_for('interview_demo_thanks'))
            participant = item.speaker
            if request.method == 'POST':
                transcript, sequence = submitted_transcript(item)
                if item.status != 'In progress' and item.transcript != transcript:
                    abort(409, 'This interview has already received a different transcript.')
            if request.method == 'POST' and item.status == 'In progress':
                store_transcript(item, transcript, sequence)
                if item.voice_hangup_at is not None:
                    # The guest finished early. Close the server side even if the browser lost its final close event.
                    item.voice_hangup_at = min(item.voice_hangup_at, time())
                item.title = (f'An interview with {item.participant_name}' if item.interview_kind == 'standalone'
                              else f'{item.participant_name} ahead of {event["title"]}')
                if item.interview_kind == 'standalone':
                    lead = f'{item.participant_name} spoke with Hotdog Fighting.'
                elif participant == 'Promoter':
                    lead = f'{item.fighter} joined Hotdog Fighting to preview {event["title"]}.'
                elif participant == 'Coach':
                    lead = (f'{item.coach_name} joined Hotdog Fighting to discuss coaching {item.fighter} '
                            f'ahead of the matchup with {item.opponent} at {event["title"]}.')
                else:
                    lead = f'{item.fighter} is listed to face {item.opponent} at {event["title"]}.'
                quotes = []
                remaining = 12000 - len(lead)
                for answer in (line.strip() for speaker, line in transcript if speaker == participant):
                    size = len(answer) + 4
                    if size > remaining:
                        break
                    quotes.append(f'“{answer}”')
                    remaining -= size
                item.body = '\n\n'.join([lead, *quotes])
                item.status = 'Draft ready'
                now = datetime.now(timezone.utc)
                item.drafted_at = now.isoformat()
                if auto_articles and item.auto_publish_consent:
                    queue_article(item, now)
        # A lost redirect can be retried after the article has been edited or published.
        # Acknowledge after the storage transaction commits, without touching editorial state.
        if item.status in ('Draft ready', 'Published'):
            session['interview_receipt'] = item.nonce
            return redirect(url_for('interview_thanks'))
        paused = regional_limits(slug)['paused']
        changed_matchup = bool(item.voice_session_id) and item.interview_kind in ('fighter', 'coach') and not current_matchup(
            item, roster(slug, event))
        return render_template('interview_preview.html', view='voice', item=item, event=event,
                               csrf=lambda: voice_form_signer(session['csrf']).dumps([slug, *claim]),
                               auto_articles=auto_articles and item.auto_publish_consent,
                               voice_available=bool(api_key) and not paused and not (
                                   item.voice_start_requested or item.voice_session_id),
                               voice_configured=bool(api_key), voice_paused=paused, changed_matchup=changed_matchup)

    @app.post('/interview/voice-session')
    def interview_voice_session():
        slug, *claim = claimed_bout()
        event = {} if slug == STANDALONE_SLUG else desk_event(slug)
        with store().card(slug) as entries:
            recipient = current_interview(entries, *claim)
        if recipient.interview_kind in ('fighter', 'coach'):
            if not current_matchup(recipient, roster(slug, event)):
                return {'error': 'This matchup has changed. Ask the organizer for a new interview link.'}, 410
            try:
                event['fighter_briefs'] = store().briefs(slug, {recipient.fighter: recipient.opponent})
            except STORAGE_ERRORS as error:
                app.logger.warning('Interview brief unavailable (%s)', type(error).__name__)
                return {'error': 'Your interview could not be prepared yet. Refresh this page and try again.'}, 503
        if recipient.demo_reusable:
            try:
                briefs = store().brief_records(slug, opponents=dict(roster(slug, event)))
            except STORAGE_ERRORS as error:
                app.logger.warning('Demo research unavailable (%s)', type(error).__name__)
                return {'error': 'The card research is temporarily unavailable.', 'retryable': True}, 503
            event['demo_card_research'] = build_promoter_briefing(event, briefs, include_missing=True)
            event['demo_memory'] = recipient.demo_memory
        with store().card(slug, write=True) as entries:
            item = current_interview(entries, *claim)
            if item.voice_start_requested or item.voice_session_id:
                return {'error': 'This invite has already requested a voice interview.'}, 409
            options = regional_limits(slug)
            if options['paused']:
                return {'error': 'The owner paused new voice interviews for this card. Try again later.',
                        'retryable': item.interview_kind == 'demo'}, 409
            if item.interview_kind == 'demo':
                event.update(interview_kind='demo', voice_minutes=DEMO_MINUTES)
            elif item.interview_kind == 'standalone':
                event.update(interview_kind='standalone', guest_role=item.guest_role, topic=item.topic,
                             voice_minutes=item.interview_minutes)
            elif item.interview_kind == 'promoter':
                event.update(interview_kind='promoter', promoter_name=item.fighter,
                             promoter_briefing=item.promoter_briefing, voice_minutes=item.interview_minutes)
            else:
                event['voice_minutes'] = options['minutes']
                if item.interview_kind == 'coach':
                    event.update(interview_kind='coach', coach_name=item.coach_name)
            if not api_key:
                return {'error': 'Voice interviews are unavailable until the organizer configures the voice service.'}, 503
            sdp = request.form.get('sdp', '')
            if not sdp.startswith('v=0') or not 0 < len(sdp) <= 24000:
                return {'error': 'The browser could not prepare the microphone connection.',
                        'retryable': item.interview_kind == 'demo'}, 400
            item.voice_start_requested = True
        started = monotonic()
        cutoff = time() + event['voice_minutes'] * 60

        def unconfirmed_setup(message):
            if item.interview_kind == 'demo':
                with store().card(slug, write=True) as entries:
                    current_interview(entries, *claim).status = 'Demo interrupted'
                message += ' Ask the organizer for a fresh demo link.'
            return {'error': message}, 502

        try:
            provider_id, answer = create_voice_session(api_key, sdp, item.fighter, item.opponent, event)
        except HTTPError as error:
            details = [f'The voice service declined the connection (HTTP {error.code})']
            try:
                with error:
                    provider_error = json.loads(error.read(8192)).get('error', {})
            except (OSError, ValueError, AttributeError):
                provider_error = {}
            if isinstance(provider_error, dict):
                for label, key in (('code', 'code'), ('field', 'param')):
                    value = provider_error.get(key)
                    if (isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.\[\]-]{1,80}', value)
                            and not re.search(r'openai|gpt', value, re.I)):
                        details.append(f'{label} {value}')
            description = ' · '.join(details)
            app.logger.warning('%s', description)
            if not 400 <= error.code < 500 or error.code == 408:
                return unconfirmed_setup(description)
            # A definitive refusal created no session. Keep the one-call reservation for ambiguous outcomes.
            with store().card(slug, write=True) as entries:
                current_interview(entries, *claim).voice_start_requested = False
            retryable = item.interview_kind == 'demo'
            if error.code == 429:
                return {'error': ('The voice service is busy. Wait a moment and try again.' if retryable else
                                  'The voice service is busy. Wait a moment and refresh this page to try again.'),
                        'retryable': retryable}, 429
            description += ('. Try again after the setup issue is resolved.' if retryable else
                            '. After the setup issue is resolved, refresh this page to try again.')
            return {'error': description, 'retryable': retryable}, 502
        except OSError as error:
            reason = error.reason if isinstance(error, URLError) else error
            if isinstance(reason, (gaierror, ConnectionRefusedError)):
                with store().card(slug, write=True) as entries:
                    current_interview(entries, *claim).voice_start_requested = False
                retryable = item.interview_kind == 'demo'
                return {'error': ('The server could not connect to the voice service. Try again shortly.' if retryable else
                                  'The server could not connect to the voice service. Refresh this page to try again.'),
                        'retryable': retryable}, 502
            return unconfirmed_setup('The server could not confirm the voice connection.')
        except (ValueError, KeyError, TypeError):
            return unconfirmed_setup('The voice service returned an incomplete connection.')
        incomplete_answer = answer is None
        try:
            with store().card(slug, write=True) as entries:
                current = current_interview(entries, *claim)
                current.voice_session_id = provider_id
                current.voice_hangup_at = time() if incomplete_answer else cutoff
                if incomplete_answer and current.interview_kind == 'demo':
                    current.status = 'Demo interrupted'
        except Exception:
            # No answer was delivered. An untracked provider session should be ended immediately.
            hang_up(api_key, provider_id)
            raise
        if incomplete_answer:
            schedule_voice_hangup(0, slug, item.storage_pair, provider_id)
            return {'error': 'The voice service returned an incomplete connection.'}, 502
        remaining = max(0, event['voice_minutes'] * 60 - (monotonic() - started))
        schedule_voice_hangup(remaining, slug, item.storage_pair, provider_id)
        return {'sdp': answer, 'seconds_remaining': remaining}

    @app.get('/interview/thanks')
    def interview_thanks():
        return render_template('interview_preview.html', view='thanks', receipt_nonce=session.get('interview_receipt'))

    @app.get('/interview/demo-complete')
    def interview_demo_thanks():
        return render_template('interview_preview.html', view='demo_thanks')

    @app.route('/interview-desk/<slug>/<int:number>/review', methods=['GET', 'POST'])
    @app.route('/interview-desk/<slug>/promoter/review', defaults={'number': PROMOTER_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-desk/<slug>/coaches/<key>/review', defaults={'number': COACH_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-desk/<slug>/promoters/<key>/review', defaults={'number': PROMOTER_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-desk/<slug>/submissions/<key>/review', defaults={'number': STANDALONE_NUMBER}, methods=['GET', 'POST'])
    @app.route('/interview-desk/standalone/<key>/review', defaults={'slug': STANDALONE_SLUG, 'number': STANDALONE_NUMBER}, methods=['GET', 'POST'])
    def interview_review(slug, number, key=None):
        require_owner()
        standalone = slug == STANDALONE_SLUG
        if standalone and number != STANDALONE_NUMBER:
            abort(404)
        guest_kinds = {PROMOTER_NUMBER: 'promoter', COACH_NUMBER: 'coach', STANDALONE_NUMBER: 'standalone'}
        if number in guest_kinds:
            kind = guest_kinds[number]
            if kind != 'promoter' and not key:
                abort(404)
            with store().card(slug) as entries:
                guests = [item for item in entries.values() if item.interview_kind == kind]
                if key is None and len(guests) > 1:
                    if request.method == 'POST':
                        abort(409, 'Choose the promoter by name before saving this preview.')
                    return redirect(url_for('interview_desk', event=slug, _anchor='promoter-interview'))
                guest = next((row for row in guests if key is None or interview_article_key(row) == key), None)
                pair = guest.storage_pair if guest else None
        elif preview:
            pair = numbered_roster(slug).get(number)
        if preview and not standalone:
            if pair is None:
                abort(404)
            return local_interview_review(slug, pair=pair, number=number)
        with store().card(slug, write=request.method == 'POST') as entries:
            if number not in guest_kinds:
                # Old bookmarks identify the recorded matchup, even after a substitution.
                saved_fighters = (matchup for matchup, row in entries.items() if row.interview_kind == 'fighter')
                pair = numbered_roster(slug, saved_fighters).get(number)
            item = entries.get(pair)
            if item is None or item.status not in ('Draft ready', 'Published'):
                abort(404)
            revision_fields = [item.nonce, item.status, item.title, item.body, item.article_state]
            if item.can_retry_writer:
                revision_fields.append(item.article_run_after)
            revision = hashlib.sha256(json.dumps(revision_fields, ensure_ascii=False).encode()).hexdigest()
            if request.method == 'POST':
                title = request.form.get('title', '').strip()
                body = request.form.get('body', '').strip()
                action = request.form.get('action')
                if action == 'publish' and item.status == 'Published':
                    abort(404)
                supplied = request.form.get('revision')
                if (supplied is not None or item.article_state) and supplied != revision:
                    abort(409, 'This article changed. Reopen it from the desk before saving.')
                if action == 'retry-writer':
                    if not auto_articles or not item.can_retry_writer:
                        abort(409, 'This interview is not available for a writing retry.')
                    item.article_state = 'queued'
                    item.article_attempts = 0
                    item.article_run_after = timestamp(datetime.now(timezone.utc))
                    return desk_redirect(slug)
                if not (0 < len(title) <= 240 and 0 < len(body) <= 12000 and
                        (action == 'save' or action == 'publish' and item.status == 'Draft ready'
                         or action == 'withdraw' and item.status == 'Published')):
                    abort(400)
                item.title, item.body = title, body
                if item.article_state:
                    item.article_state = 'manual'
                if action == 'publish':
                    item.publish(datetime.now(timezone.utc).isoformat())
                    return redirect(url_for('preview_interview_article', slug=slug, key=interview_article_key(item)))
                if action == 'withdraw':
                    item.status = 'Draft ready'
                return desk_redirect(slug)
        event = None if standalone else desk_event(slug)
        previous_matchup = item.interview_kind in ('fighter','coach') and (item.fighter, item.opponent) not in roster(slug, event)
        return render_template('interview_preview.html' if standalone else owner_template,
                               view='review', event=event, slug=slug, item=item,
                               previous_matchup=previous_matchup, revision=revision,
                               retry_writer=auto_articles and item.can_retry_writer)

    def local_interview_review(slug, *, key=None, pair=None, number=None):
        event = desk_event(slug)
        writing = request.method == 'POST'
        with store().card(slug, write=writing) as entries:
            item = (entries.get(pair) if pair is not None else
                    next((row for row in entries.values() if interview_article_key(row) == key), None))
            if item is None or item.status not in ('Draft ready', 'Published'):
                abort(404)
            key = interview_article_key(item)
            revision_fields = [item.nonce, item.status, item.title, item.body, item.published_at]
            if item.article_state:
                revision_fields.append(item.article_state)
            revision = hashlib.sha256(json.dumps(revision_fields, ensure_ascii=False).encode()).hexdigest()
            error, code = '', 200
            title, body = item.title, item.body
            if writing:
                supplied = request.form.get('revision', '')
                if number is not None and not supplied:
                    # An older local editor can finish the exact revision it opened.
                    old = session.get('numeric_review', [])
                    supplied = old[3] if len(old) == 4 and old[:3] == [slug, number, key] else ''
                title = request.form.get('title', '').strip()
                body = request.form.get('body', '').strip()
                action = request.form.get('action')
                if not compare_digest(supplied.encode(), revision.encode()):
                    error, code = 'This interview changed in another editor. Copy your edits, then reopen the current version.', 409
                elif not (0 < len(title) <= 240 and 0 < len(body) <= 12000):
                    error, code = 'Enter a headline and article within the displayed limits.', 422
                elif (action == 'publish' and item.status == 'Draft ready') or (
                        action == 'withdraw' and item.status == 'Published') or action == 'save':
                    item.title, item.body = title, body
                    if item.article_state:
                        # A production writer may be processing this same record in PostgreSQL.
                        item.article_state = 'manual'
                    if action == 'publish':
                        item.publish(datetime.now(timezone.utc).isoformat())
                        return redirect(url_for('preview_interview_article', slug=slug, key=key))
                    if action == 'withdraw':
                        item.status = 'Draft ready'
                        flash('Interview returned to drafts. Its public link will work again when you republish.')
                    else:
                        flash('Interview changes saved.')
                    return desk_redirect(slug)
                else:
                    abort(400)
            elif number is not None:
                session['numeric_review'] = [slug, number, key, revision]
            return render_template('local_desk.html', view='review', event=event, slug=slug, item=item,
                                   edit_key=key, revision=revision, edit_title=title, edit_body=body,
                                   error=error, conflict=code == 409), code

    if preview:
        @app.route('/interview-desk/<slug>/interviews/<key>/edit', methods=['GET', 'POST'])
        def desk_interview_edit(slug, key):
            require_owner()
            return local_interview_review(slug, key=key)

    @app.post('/interview-desk/<slug>/voice-control')
    def desk_voice_control(slug):
        require_owner()
        desk_event(slug)
        pair = (request.form.get('fighter', ''), request.form.get('opponent', ''))
        action = request.form.get('action')
        with store().card(slug, write=True) as entries:
            item = entries.get(pair)
            if (not item or item.expired or item.status != 'In progress' or not compare_digest(
                    hashlib.sha256(item.nonce.encode()).hexdigest().encode(),
                    request.form.get('version', '').encode())):
                abort(409, 'The interview changed. Reopen it from the desk.')
            if action == 'release' and item.can_release_unstarted and (preview or item.interview_kind in ('fighter', 'coach')):
                item.revoked_at = datetime.now(timezone.utc).isoformat()
                flash('Unstarted interview released. The guest needs a new invite to connect.')
            elif preview and action == 'hangup' and item.voice_session_id and api_key:
                # The guest can still submit the transcript after the provider closes the call.
                provider_id = item.voice_session_id
            else:
                abort(409, 'This action is unavailable for the current voice session.')
        if action == 'hangup':
            success = hang_up(api_key, provider_id)
            flash('Voice connection ended. The guest can submit the transcript.' if success else
                  'The provider did not confirm the hangup. The scheduled time limit still applies.')
        return desk_redirect(slug)

    old_path = '/events/<slug>/interviews/<int:number>'

    @app.get('/amateur/events/<slug>/preview-interviews/<int:number>')
    @app.get('/regional/events/<slug>/preview-interviews/<int:number>')
    @app.get('/amateur' + old_path)
    @app.get('/regional' + old_path)
    @app.post('/regional' + old_path + '/comments')
    @app.post('/regional/events/<slug>/preview-interviews/<int:number>/comments')
    def legacy_interview_article(slug, number):
        pairs = LEGACY_INTERVIEW_PAIRS.get(slug, ())
        if number >= len(pairs) or ('/preview-interviews/' in request.path and not preview):
            abort(404)
        item = next((item for item in published(slug)
                     if item.interview_kind == 'fighter' and (item.fighter, item.opponent) == pairs[number]), None)
        if item is None:
            abort(404)
        endpoint = 'submit_interview_comment' if request.method == 'POST' else 'preview_interview_article'
        pagination = {key: request.args[key] for key in ('comments_page', 'comments_before', 'comments_after')
                      if key in request.args}
        return redirect(url_for(endpoint, slug=slug, key=interview_article_key(item), **pagination), code=308)

    @app.get('/regional/events/<slug>/interviews/id/<digest>')
    @app.get('/regional/interviews/id/<digest>', defaults={'slug': STANDALONE_SLUG})
    def interview_by_id(slug, digest):
        # Keep links in audience reports usable without including the fighter's name.
        if not re.fullmatch(r'[a-f0-9]{24}', digest):
            abort(404)
        for item in published(slug):
            key = interview_article_key(item)
            if key.rsplit('-', 1)[1] == digest:
                return redirect(url_for('preview_interview_article', slug=slug, key=key))
        abort(404)

    interview_path = '/events/<slug>/interviews/<key>'
    @app.get('/amateur' + interview_path)
    @app.get('/regional' + interview_path)
    @app.get('/regional/interviews/<key>', defaults={'slug': STANDALONE_SLUG})
    @app.post('/regional' + interview_path + '/comments', endpoint='submit_interview_comment')
    @app.post('/regional/interviews/<key>/comments', defaults={'slug': STANDALONE_SLUG}, endpoint='submit_interview_comment')
    def preview_interview_article(slug, key):
        if slug == STANDALONE_SLUG:
            item = next((row for row in published(slug)
                         if row.interview_kind == 'standalone' and interview_article_key(row) == key), None)
            if item is None:
                abort(404)
            article = dict(title=item.title, type=item.article_kind, body=item.body, published_on=item.published_on,
                           guest=item.participant_name, role=item.guest_role, sport=item.sport, state=item.coverage_state,
                           staff_pen_name=item.staff_pen_name)
            return discussion_page(None, 'preview_interview_article', 'submit_interview_comment',
                                   thread_key=interview_thread_key(item), article=article)
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None:
            abort(404)
        item = next((item for item in published(slug) if interview_article_key(item) == key), None)
        if item is None:
            abort(404)
        lineup = event_bout_lineup(event, cached_amateur_lineup(app.config['DB_FILE'], slug))
        anchor = next((bout['anchor'] for bout in lineup
                       if {bout['red'], bout['blue']} == {item.fighter, item.opponent}), None)
        has_matchup = item.interview_kind in ('fighter', 'coach')
        article = dict(title=item.title, type=item.article_kind,
                       body=item.body, published_on=item.published_on, staff_pen_name=item.staff_pen_name,
                       matchup=f'{item.fighter} vs. {item.opponent}' if has_matchup else '', bout_anchor=anchor)
        return discussion_page(event, 'preview_interview_article', 'submit_interview_comment',
                               thread_key=interview_thread_key(item), article=article)

if __name__ == '__main__':
    from apscheduler.schedulers.background import BackgroundScheduler

    parser = argparse.ArgumentParser(description='Run the loopback-only Interview Desk.')
    parser.add_argument('--local-desk', action='store_true', help='Save interviews locally across restarts.')
    parser.add_argument('--port', type=int, help='Listen port (durable local desk 8023, regular preview 8012).')
    args = parser.parse_args()
    private_db = Path(__file__).with_name('.interview-desk.sqlite3') if args.local_desk else None
    default_port = 8023 if args.local_desk else 8012
    app = create_preview_app(local_interview_db=private_db)
    scheduler = BackgroundScheduler(timezone='UTC')
    schedule_voice_cutoffs(app, scheduler)
    scheduler.start()
    try:
        serve(app, host='127.0.0.1', port=args.port if args.port is not None else default_port)
    finally:
        scheduler.shutdown(wait=True)

"""Run the local Amateur interview workflow preview."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import hmac
import json
import os
import re
from secrets import compare_digest, token_urlsafe
from threading import Timer
from time import monotonic, time
from urllib.error import HTTPError

from flask import abort, flash, g, redirect, render_template, request, session, url_for
from psycopg import Error as PostgresError
from waitress import serve

from ai_grouping import settings
from amateur_coverage import COVERAGE
from amateur_events import regional_event
from fighter_brief_submission import register_brief_submission
from interview_storage import Interview, InterviewStore, preview_storage_settings
from interview_voice import VOICE_LIMIT_SECONDS, create_voice_session, hang_up
from regional_discussion import discussion_page, interview_thread_key

DEMO_PASSCODE = 'frank-preview'
INVITES_PER_CARD = 6
MODERATION_PAGE_SIZE = 50
PRIVATE_ENDPOINTS = {
    'interview_login', 'interview_logout', 'interview_desk', 'interview_invites',
    'interview_accept', 'interview_questions', 'interview_voice_session',
    'interview_thanks', 'interview_review', 'fighter_briefs_submission',
    'event_comment_queue', 'review_event_comment',
}


def create_preview_app(db_file=None, database_url=None):
    from app import create_app

    configured_url, session_key = preview_storage_settings()
    database_url = configured_url if database_url is None else database_url
    if database_url and not session_key:
        raise RuntimeError('INTERVIEW_SESSION_KEY is required for the Postgres Interview Desk.')
    app = create_app(db_file, discussion_database_url=database_url)
    app.config.update(INTERVIEW_PREVIEW=True, TEMPLATES_AUTO_RELOAD=True,
                      INTERVIEW_PERSISTENT=bool(database_url), SESSION_COOKIE_NAME='hotdog_interview_session',
                      SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=65536)
    app.secret_key = session_key if database_url else token_urlsafe(32)
    owner_hash = hashlib.sha256(DEMO_PASSCODE.encode()).hexdigest()
    register_interview_desk(app, database_url, owner_hash, preview=True)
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


def register_interview_desk(app, database_url, owner_hash, preview=False):
    app.config['INTERVIEW_DESK_ENABLED'] = True
    api_key, _ = settings()

    @lru_cache(maxsize=1)
    def store():
        return InterviewStore(database_url, COVERAGE)

    upload_key = os.getenv('DOT_BRIEF_UPLOAD_KEY', '')
    upload_hash = os.getenv('DOT_BRIEF_UPLOAD_KEY_HASH', '')
    if preview and len(upload_key) >= 24:
        upload_hash = hashlib.sha256(upload_key.encode()).hexdigest()
    if re.fullmatch('[a-f0-9]{64}', upload_hash) and upload_hash != owner_hash:
        register_brief_submission(app, COVERAGE, store, upload_hash)

    @app.before_request
    def protect_interview_requests():
        if preview and (request.remote_addr != '127.0.0.1'
                        or request.host.split(':', 1)[0] not in ('localhost', '127.0.0.1')):
            abort(403)
        g.private_interview_page = request.endpoint in PRIVATE_ENDPOINTS
        if g.private_interview_page:
            request.max_content_length = 65536
        if request.method == 'POST' and g.private_interview_page:
            csrf = session.get('csrf')
            if not csrf or not compare_digest(csrf.encode(), request.form.get('csrf', '').encode()):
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

    @app.context_processor
    def preview_context():
        return {'csrf': lambda: session.setdefault('csrf', token_urlsafe(24)),
                'published_interviews': published, 'published_by_sport': published_by_sport,
                'interview_invite_url': interview_invite_url}

    def published(slug):
        try:
            with store().card(slug) as entries:
                return [(number, entries[bout]) for number, bout in enumerate(roster(slug))
                        if bout in entries and entries[bout].status == 'Published']
        except PostgresError as error:
            if request.endpoint in ('amateur', 'amateur_event_page', 'submit_event_comment'):
                app.logger.warning('Published interviews unavailable (%s)', type(error).__name__)
                return []
            raise

    def published_by_sport(sport):
        stories = []
        for slug in COVERAGE:
            event = regional_event(app.config['DB_FILE'], slug)
            if event and event['category'] == sport:
                stories.extend((slug, event['title'], number, item) for number, item in published(slug))
        return stories

    def desk_redirect(slug):
        return redirect(url_for('interview_desk', event=slug))

    def owner_signed_in():
        return session.get('interview_owner', 0) > time()

    def require_owner():
        if not owner_signed_in():
            abort(403)

    def claimed_bout():
        claim = session.get('fighter_interview')
        if not claim or len(claim) != 4 or claim[0] not in COVERAGE:
            abort(403)
        return claim

    def current_interview(entries, fighter, opponent, nonce):
        item = entries.get((fighter, opponent))
        if item is None or item.nonce != nonce or item.status != 'In progress':
            abort(410)
        return item

    def invite_token(slug, item):
        identity = json.dumps([slug, item.fighter, item.opponent, item.nonce]).encode()
        return hmac.new(app.secret_key.encode(), identity, 'sha256').hexdigest()

    def interview_invite_url(slug, number, item):
        path = url_for('interview_accept', slug=slug, number=number, token=invite_token(slug, item), _external=preview)
        return path if preview else f'https://hotdogfighting.com{path}'

    def roster(slug):
        event = COVERAGE.get(slug)
        if event is None:
            abort(404)
        return [(fighter, opponent) for red, blue, _, _ in event['bouts']
                for fighter, opponent in ((red, blue), (blue, red))]

    @app.route('/interview-desk/login', methods=['GET', 'POST'])
    def interview_login():
        if request.method == 'POST':
            passcode_hash = hashlib.sha256(request.form.get('passcode', '').encode()).hexdigest()
            if not compare_digest(owner_hash, passcode_hash):
                return render_template('interview_preview.html', view='login', error='The desk passcode was rejected.'), 401
            session.clear()
            session['interview_owner'] = int(time()) + 8 * 60 * 60
            return redirect(url_for('interview_desk'))
        return render_template('interview_preview.html', view='login')

    @app.post('/interview-desk/logout')
    def interview_logout():
        session.pop('interview_owner', None)
        return redirect(url_for('interview_login'))

    def comment_thread_links(comments):
        links = {}
        interview_slugs = {item.event_slug for item in comments if item.thread_key.startswith('interview:')}
        for slug in {item.event_slug for item in comments}:
            card = regional_event(app.config['DB_FILE'], slug)
            if not card:
                continue
            links[slug, ''] = (card['title'], url_for('amateur_event_page', slug=slug, _anchor='discussion'))
            for story_slug, article in card['articles'].items():
                links[slug, 'story:' + story_slug] = (
                    article['title'], url_for('amateur_story', slug=slug, story_slug=story_slug, _anchor='discussion'))
            if slug in interview_slugs and slug in COVERAGE:
                for number, item in published(slug):
                    links[slug, interview_thread_key(item)] = (
                        item.title, url_for('preview_interview_article', slug=slug, number=number, _anchor='discussion'))
        return links

    def comment_review_page():
        page = request.args.get('page', 1, type=int)
        if not 1 <= page <= 1_000_000:
            abort(404)
        return page

    @app.get('/interview-desk/comments')
    def event_comment_queue():
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        store = app.extensions['regional_discussions']
        page = comment_review_page()
        pending = request.args.get('status') == 'pending'
        load = store.pending if pending else store.recent
        rows = load(limit=MODERATION_PAGE_SIZE + 1, offset=(page - 1) * MODERATION_PAGE_SIZE)
        if not rows and page > 1:
            return redirect(url_for('event_comment_queue', status='pending' if pending else None))
        comments = rows[:MODERATION_PAGE_SIZE]
        return render_template('interview_preview.html', view='comments',
                               comments=comments, links=comment_thread_links(comments), page=page,
                               has_next=len(rows) > MODERATION_PAGE_SIZE, pending=pending,
                               has_pending=pending or bool(store.pending(limit=1)))

    @app.post('/interview-desk/comments/<int:comment_id>')
    def review_event_comment(comment_id):
        require_owner()
        action = request.form.get('action')
        page = comment_review_page()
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
        return redirect(url_for('event_comment_queue', page=page if page > 1 else None,
                                status='pending' if action != 'remove' else None), code=303)

    @app.get('/interview-desk')
    def interview_desk():
        if not owner_signed_in():
            return redirect(url_for('interview_login'))
        slug = request.args.get('event', next(iter(COVERAGE)))
        fighters = roster(slug)
        with store().card(slug) as interviews:
            entries = {number: interviews[bout] for number, bout in enumerate(fighters) if bout in interviews}
            used = sum(not item.expired for item in interviews.values())
            batch = [(number, entries[number]) for number in session.get('invite_batch', {}).get(slug, [])
                     if number in entries and entries[number].status == 'Invited' and not entries[number].expired]
        return render_template('interview_preview.html', view='desk', events=COVERAGE,
                               event=COVERAGE[slug], slug=slug, fighters=fighters,
                               entries=entries, used=used, limit=INVITES_PER_CARD, batch=batch,
                               brief_names=store().briefs(slug))

    @app.post('/interview-desk/<slug>/invites')
    def interview_invites(slug):
        require_owner()
        fighters = roster(slug)
        try:
            selected = list(dict.fromkeys(map(int, request.form.getlist('fighters'))))
        except ValueError:
            abort(400)
        if any(not 0 <= number < len(fighters) for number in selected):
            abort(400)
        if not selected:
            flash('Select at least one fighter to create invites.')
            return desk_redirect(slug)
        with store().card(slug, write=True) as entries:
            available = INVITES_PER_CARD - sum(not item.expired for item in entries.values())
            pending = [number for number in selected if fighters[number] not in entries or entries[fighters[number]].expired]
            if len(pending) > available:
                flash(f'This card has {available} interview spots left. Select fewer fighters and try again.')
                return desk_redirect(slug)
            if not pending:
                flash('The selected fighters already have interviews or active invites.')
                return desk_redirect(slug)
            entries.update((fighters[number], Interview(*fighters[number])) for number in pending)
        batches = session.get('invite_batch', {})
        batches[slug] = pending
        session['invite_batch'] = batches
        return desk_redirect(slug)

    @app.route('/interview-invite/<slug>/<int:number>/<token>', methods=['GET', 'POST'])
    def interview_accept(slug, number, token):
        fighters = roster(slug)
        if number >= len(fighters):
            abort(404)
        with store().card(slug, write=request.method == 'POST') as entries:
            item = entries.get(fighters[number])
            if item is None or not compare_digest(invite_token(slug, item).encode(), token.encode()):
                abort(404)
            if item.status != 'Invited' or item.expired:
                abort(410, 'This invite has been used or has expired.')
            if request.method == 'POST' and request.form.get('consent') == 'yes':
                item.status = 'In progress'
                item.consented_at = datetime.now(timezone.utc).isoformat()
                session['fighter_interview'] = [slug, item.fighter, item.opponent, item.nonce]
                return redirect(url_for('interview_questions'))
        return render_template('interview_preview.html', view='invite', item=item, event=COVERAGE[slug])

    @app.route('/interview', methods=['GET', 'POST'])
    def interview_questions():
        slug, *claim = claimed_bout()
        event = COVERAGE[slug]
        with store().card(slug, write=request.method == 'POST') as entries:
            item = current_interview(entries, *claim)
            if request.method == 'POST':
                if not item.voice_session_id:
                    abort(409)
                try:
                    transcript = json.loads(request.form.get('transcript', '[]'))
                except ValueError:
                    abort(400)
                if not isinstance(transcript, list) or not 1 <= len(transcript) <= 250:
                    abort(400)
                for turn in transcript:
                    if (not isinstance(turn, list) or len(turn) != 2 or turn[0] not in ('Fighter', 'Interviewer')
                            or not isinstance(turn[1], str) or not turn[1].strip()):
                        abort(400)
                answers = [line.strip() for speaker, line in transcript if speaker == 'Fighter']
                if not answers or sum(len(line) for _, line in transcript) > 24000:
                    abort(400)
                item.transcript = transcript
                item.title = f'{item.fighter} ahead of {event["title"]}'
                lead = f'{item.fighter} is listed to face {item.opponent} at {event["title"]}.'
                quotes = []
                remaining = 12000 - len(lead)
                for answer in answers:
                    size = len(answer) + 4
                    if size > remaining:
                        break
                    quotes.append(f'“{answer}”')
                    remaining -= size
                item.body = '\n\n'.join([lead, *quotes])
                item.status = 'Draft ready'
                session.pop('fighter_interview')
                return redirect(url_for('interview_thanks'))
        return render_template('interview_preview.html', view='voice', item=item, event=event,
                               voice_available=bool(api_key) and not item.voice_start_requested,
                               voice_configured=bool(api_key))

    @app.post('/interview/voice-session')
    def interview_voice_session():
        slug, *claim = claimed_bout()
        event = {**COVERAGE[slug], 'fighter_briefs': store().briefs(slug)}
        with store().card(slug, write=True) as entries:
            item = current_interview(entries, *claim)
            if not api_key:
                return {'error': 'The preview is missing its server-side OpenAI API key.'}, 503
            sdp = request.form.get('sdp', '')
            if not sdp.startswith('v=0') or not 0 < len(sdp) <= 24000:
                return {'error': 'The browser could not prepare the microphone connection.'}, 400
            if item.voice_start_requested:
                return {'error': 'This invite has already requested a voice interview.'}, 409
            item.voice_start_requested = True
        started = monotonic()
        try:
            provider_id, answer = create_voice_session(api_key, sdp, item.fighter, item.opponent, event)
        except HTTPError as error:
            details = [f'OpenAI rejected the Live session (HTTP {error.code})']
            try:
                provider_error = json.loads(error.read(8192)).get('error', {})
            except (OSError, ValueError, AttributeError):
                provider_error = {}
            if isinstance(provider_error, dict):
                for label, key in (('code', 'code'), ('field', 'param')):
                    value = provider_error.get(key)
                    if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.\[\]-]{1,80}', value):
                        details.append(f'{label} {value}')
            description = ' · '.join(details)
            app.logger.warning('%s', description)
            return {'error': description}, 502
        except OSError:
            return {'error': 'The local server could not reach OpenAI Live.'}, 502
        except (ValueError, KeyError, TypeError):
            return {'error': 'OpenAI did not return a usable voice connection.'}, 502
        remaining = max(0, VOICE_LIMIT_SECONDS - (monotonic() - started))
        timer = Timer(remaining, hang_up, args=(api_key, provider_id))
        timer.daemon = True
        timer.start()
        with store().card(slug, write=True) as entries:
            current_interview(entries, *claim).voice_session_id = provider_id
        return {'sdp': answer, 'seconds_remaining': remaining}

    @app.get('/interview/thanks')
    def interview_thanks():
        return render_template('interview_preview.html', view='thanks')

    @app.route('/interview-desk/<slug>/<int:number>/review', methods=['GET', 'POST'])
    def interview_review(slug, number):
        require_owner()
        fighters = roster(slug)
        if number >= len(fighters):
            abort(404)
        with store().card(slug, write=request.method == 'POST') as entries:
            item = entries.get(fighters[number])
            if item is None or item.status != 'Draft ready':
                abort(404)
            if request.method == 'POST':
                title = request.form.get('title', '').strip()
                body = request.form.get('body', '').strip()
                action = request.form.get('action')
                if not (0 < len(title) <= 240 and 0 < len(body) <= 12000 and action in ('save', 'publish')):
                    abort(400)
                item.title, item.body = title, body
                if action == 'publish':
                    item.status = 'Published'
                    item.published_at = datetime.now(timezone.utc).isoformat()
                    return redirect(url_for('preview_interview_article', slug=slug, number=number))
                return desk_redirect(slug)
        return render_template('interview_preview.html', view='review', event=COVERAGE[slug], item=item)

    interview_path = '/events/<slug>/preview-interviews/<int:number>' if preview else '/events/<slug>/interviews/<int:number>'

    @app.get('/amateur' + interview_path)
    @app.get('/regional' + interview_path)
    @app.post('/regional' + interview_path + '/comments', endpoint='submit_interview_comment')
    def preview_interview_article(slug, number):
        item = dict(published(slug)).get(number) if slug in COVERAGE else None
        if item is None:
            abort(404)
        article = dict(title=item.title, type='Interview', body=item.body, published_on=item.published_on,
                       matchup=f'{item.fighter} vs. {item.opponent}', bout_anchor=f'bout-{number // 2 + 1}')
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None:
            abort(404)
        return discussion_page(event, 'preview_interview_article', 'submit_interview_comment',
                               thread_key=interview_thread_key(item), article=article)

if __name__ == '__main__':
    serve(create_preview_app(), host='127.0.0.1', port=8012)

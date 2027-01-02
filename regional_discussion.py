"""Public comments on Regional events, editorial stories and published interviews."""

from hashlib import sha256
import json
import re
from secrets import token_urlsafe
import sqlite3

from flask import abort, current_app, make_response, redirect, render_template, request, session, url_for
from itsdangerous import BadData, SignatureExpired, URLSafeTimedSerializer
from psycopg import Error as PostgresError

from amateur_coverage import event_bout_lineup
from amateur_events import PACIFIC, cached_amateur_lineup, lineup_info, regional_event
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_corners import lineup_corners
from regional_discussion_store import DiscussionStore
from regional_editorial import publication_time, without_sources
from regional_poll_routes import event_poll_views


COMMENTS_PER_PAGE = 20
MONDAY_FINISH_SLUG = 'series:monday-finish'
STORAGE_ERRORS = (sqlite3.Error, PostgresError)
RECEIPT_SECONDS = 600
RECEIPT_MESSAGES = {'posted': 'Your comment is posted.', 'duplicate': 'You already submitted this comment.'}


def read_comment_receipt(signer, identity, visitor):
    receipt_id = request.args.get('comment_receipt', '')
    if request.method != 'GET' or not re.fullmatch(r'[\w-]{16}', receipt_id, re.ASCII):
        return None
    cookie = 'regional_ack_' + receipt_id
    signed = request.cookies.get(cookie)
    if signed:
        try:
            claim = signer.loads(signed, max_age=RECEIPT_SECONDS, salt='regional-comment-receipt')
        except BadData:
            return None
        if (isinstance(claim, list) and len(claim) == 6 and claim[:3] == [identity, visitor, receipt_id]
                and claim[4] in RECEIPT_MESSAGES):
            return cookie, claim[3], claim[4], claim[5]
    return None


def comment_boundary(parameter):
    value = request.args.get(parameter)
    if value is None:
        return None
    pieces = value.split('.')
    if len(pieces) != 2 or not all(p.isascii() and p.isdigit() and len(p) <= 19 for p in pieces):
        abort(404)
    boundary = tuple(map(int, pieces))
    if max(boundary) > 2**63 - 1:
        abort(404)
    return boundary


def interview_thread_key(item):
    # Roster positions can change. The interview store identifies a fighter by this pair within a card.
    pair = item.storage_pair if getattr(item, 'interview_kind', 'fighter') in ('coach', 'standalone') else (item.fighter, item.opponent)
    identity = json.dumps(pair, ensure_ascii=False).encode()
    return 'interview:' + sha256(identity).hexdigest()


def register_event_discussions(app, database_url):
    db_file = app.config['DB_FILE']
    app.extensions['regional_discussions'] = DiscussionStore(db_file, database_url)
    app.add_template_filter(lineup_corners, 'lineup_corners')
    app.add_template_filter(without_sources, 'without_sources')

    @app.template_filter('newest_event_coverage')
    def newest_event_coverage(articles, interviews):
        coverage = [(publication_time(dict(published_at=item.published_at, published_on=item.published_on)),
                     None, item) for item in interviews]
        coverage.extend((publication_time(article), slug, article) for slug, article in articles.items())
        coverage.sort(key=lambda entry: entry[0], reverse=True)
        return [(slug, item) for _, slug, item in coverage]

    @app.template_filter('comment_date')
    def comment_date(value):
        local = value.astimezone(PACIFIC)
        clock = local.strftime('%I:%M %p %Z').lstrip('0')
        return f'{local:%b} {local.day}, {local.year} · {clock}'

    @app.get('/amateur/events/<slug>')
    @app.get('/regional/events/<slug>')
    @app.post('/regional/events/<slug>/comments', endpoint='submit_event_comment')
    def amateur_event_page(slug):
        if request.method in ('GET', 'HEAD') and (canonical := REGIONAL_EVENT_ALIASES.get(slug)):
            return redirect(url_for('amateur_event_page', slug=canonical, matchup=request.args.get('matchup')), code=301)
        event = regional_event(db_file, slug)
        if event is None:
            abort(404)
        lineup = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        nationwide = app.extensions.get('nationwide')
        checks = nationwide.lineup_checks(slug=slug) if nationwide else {}
        event['lineup_info'] = lineup_info(slug, lineup or event.get('promoter_bouts'), checks)
        return discussion_page(event, 'amateur_event_page', 'submit_event_comment', lineup=lineup)


def discussion_page(event, page_endpoint, comment_endpoint, *, thread_key='', thread_slug=None, article=None, lineup=None):
    slug = request.view_args['slug']
    if article is not None:
        article = dict(article, summary=without_sources(article.get('summary')),
                       body=without_sources(article.get('body')))

    def render(**discussion):
        return render_template(
            'amateur_story.html' if article is not None else 'amateur_event.html',
            event=event, event_slug=slug, lineup=lineup, article=article,
            polls=event_poll_views(event, slug, lineup) if lineup else {}, **discussion)

    # A moved story's public links use the primary event. Its existing comments
    # and signed forms still belong to the original event and article.
    return discussion_response(page_endpoint, comment_endpoint, slug=thread_slug or slug, thread_key=thread_key,
                               thread_title=article['title'] if article is not None else None, render=render)


def discussion_response(page_endpoint, comment_endpoint, *, slug, thread_key, thread_title, render):
    """Bind the form, receipts and pagination to a public page resolved by its route."""
    route_values = request.view_args
    identity = [slug, thread_key]
    store = current_app.extensions['regional_discussions']
    signer = URLSafeTimedSerializer(current_app.secret_key, salt='regional-event-comment')
    visitor = session.setdefault('discussion_visitor', token_urlsafe(24))
    page_path = url_for(page_endpoint, **route_values)
    cookie_options = dict(path=page_path, httponly=True, samesite='Lax',
                          secure=request.is_secure or current_app.config['SESSION_COOKIE_SECURE'])

    def discussion_url(boundary=None, comment=None):
        params = {boundary: f'{int(comment.created_at.timestamp())}.{comment.id}'} if comment else {}
        return url_for(page_endpoint, **route_values, **params, _anchor='discussion')

    def render_page(*, name='', body='', error='', status=200, retry_token=None, result=None):
        page = request.args.get('comments_page', 1, type=int)
        before = comment_boundary('comments_before')
        after = comment_boundary('comments_after')
        if not 1 <= page <= 1_000_000 or (before and after) or (page > 1 and (before or after)):
            abort(404)
        unavailable = False
        try:
            comments = store.approved(slug, limit=COMMENTS_PER_PAGE + 1, offset=(page - 1) * COMMENTS_PER_PAGE,
                                      thread_key=thread_key, before=before, after=after)
            if not comments and (page > 1 or before or after) and request.method == 'GET':
                return redirect(discussion_url())
        except STORAGE_ERRORS as exc:
            current_app.logger.warning('Discussion unavailable (%s)', type(exc).__name__)
            comments = []
            unavailable = True

        more = len(comments) > COMMENTS_PER_PAGE
        comments = comments[:COMMENTS_PER_PAGE]
        if after:
            comments.reverse()
        has_newer = more if after else before or page > 1
        has_older = after or more
        form_id = signer.loads(retry_token)[2] if retry_token else token_urlsafe(18)
        token = retry_token or signer.dumps([identity, visitor, form_id])
        notice = ''
        acknowledged_form = None
        acknowledged_revision = None
        confirmation = read_comment_receipt(signer, identity, visitor)
        legacy = session.get('discussion_receipt')
        if confirmation:
            _, acknowledged_form, result, acknowledged_revision = confirmation
            notice = RECEIPT_MESSAGES[result]
        elif request.method == 'GET' and not request.args.get('comment_receipt') and legacy and legacy['thread'] == identity:
            notice = legacy['message']
            result = legacy.get('result')
            acknowledged_form = legacy.get('form_id')
            session.pop('discussion_receipt')
        response = make_response(render(
            share_path=page_path,
            discussion_is_article=thread_title is not None,
            discussion_action=url_for(comment_endpoint, **route_values, _anchor='discussion'),
            discussion_comments=comments, discussion_csrf=token,
            discussion_form_id=form_id, discussion_acknowledged_form=acknowledged_form,
            discussion_acknowledged_revision=acknowledged_revision,
            discussion_notice=notice, discussion_name=name, discussion_body=body,
            discussion_error=error, discussion_unavailable=unavailable, discussion_result=result,
            discussion_newer_url=discussion_url('comments_after', comments[0]) if comments and has_newer else None,
            discussion_older_url=discussion_url('comments_before', comments[-1]) if comments and has_older else None,
        ), status)
        response.cache_control.no_store = True
        if confirmation:
            response.delete_cookie(confirmation[0], **cookie_options)
        return response

    if request.method != 'POST':
        return render_page()

    request.max_content_length = 24576
    request.max_form_parts = 6
    name = request.form.get('display_name', '').strip()
    body = request.form.get('body', '').replace('\r\n', '\n').replace('\r', '\n').strip()
    token = request.form.get('csrf', '')
    expired = False
    try:
        claim = signer.loads(token, max_age=24 * 3600)
    except SignatureExpired:
        # Renewal still requires a valid signature and the original browser and thread.
        # Retain the submission key because the first POST may already have committed.
        claim = signer.loads(token)
        expired = True
    except BadData:
        claim = None
    matches = isinstance(claim, list) and len(claim) == 3 and claim[:2] == [identity, visitor]
    if expired or not matches:
        return render_page(name=name, body=body, status=400, result='expired',
                           retry_token=signer.dumps(claim) if matches else None,
                           error='Your comment form expired. Review your comment and submit again.')
    if not name or len(name) > 60 or not name.isprintable():
        return render_page(name=name, body=body, status=422, retry_token=token, result='invalid',
                           error='Enter a display name of up to 60 characters on one line.')
    if not body or len(body) > 1200 or '\x00' in body:
        return render_page(name=name, body=body, status=422, retry_token=token, result='invalid',
                           error='Enter a comment of up to 1,200 characters.')
    try:
        result = store.submit(slug, name, body, sha256(visitor.encode()).hexdigest(), claim[2],
                              thread_key=thread_key, thread_title=thread_title or '')
    except STORAGE_ERRORS as exc:
        current_app.logger.warning('Comment submission unavailable (%s)', type(exc).__name__)
        return render_page(name=name, body=body, status=503, retry_token=token, result='unavailable',
                           error='We couldn’t confirm your submission. Please try again in a moment.')
    if result == 'rate_limited':
        response = render_page(name=name, body=body, status=429, retry_token=token, result='rate_limited',
                               error='You’ve reached the comment limit. Try again in 10 minutes.')
        response.headers['Retry-After'] = '600'
        return response
    if result == 'form_reused':
        return render_page(name=name, body=body, status=409, result='form_reused',
                           error='This form was already used. Submit again to post your new comment.')
    # Each redirect consumes its own cookie even when other tabs post concurrently.
    receipt_id = token_urlsafe(12)
    outcome = 'posted' if result == 'submitted' else 'duplicate'
    revision = request.form.get('draft_revision', '')
    if not re.fullmatch(r'[0-9a-f]{32}', revision):
        revision = ''
    receipt = signer.dumps([identity, visitor, receipt_id, claim[2], outcome, revision], salt='regional-comment-receipt')
    response = redirect(url_for(page_endpoint, **route_values, comment_receipt=receipt_id, _anchor='discussion'), code=303)
    response.set_cookie('regional_ack_' + receipt_id, receipt, max_age=RECEIPT_SECONDS, **cookie_options)
    response.cache_control.no_store = True
    return response

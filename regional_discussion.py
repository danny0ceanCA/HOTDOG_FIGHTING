"""Public comments on Regional events, editorial stories and published interviews."""

from hashlib import sha256
import json
from secrets import token_urlsafe
import sqlite3

from flask import abort, current_app, make_response, redirect, render_template, request, session, url_for
from itsdangerous import BadData, URLSafeTimedSerializer
from psycopg import Error as PostgresError

from amateur_coverage import event_bout_lineup
from amateur_events import PACIFIC, cached_amateur_lineup, regional_event
from regional_discussion_store import DiscussionStore


COMMENTS_PER_PAGE = 20
STORAGE_ERRORS = (sqlite3.Error, PostgresError)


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
    identity = json.dumps([item.fighter, item.opponent], ensure_ascii=False).encode()
    return 'interview:' + sha256(identity).hexdigest()


def register_event_discussions(app, database_url):
    db_file = app.config['DB_FILE']
    app.extensions['regional_discussions'] = DiscussionStore(db_file, database_url)

    @app.template_filter('comment_date')
    def comment_date(value):
        local = value.astimezone(PACIFIC)
        clock = local.strftime('%I:%M %p %Z').lstrip('0')
        return f'{local:%b} {local.day}, {local.year} · {clock}'

    @app.get('/amateur/events/<slug>')
    @app.get('/regional/events/<slug>')
    @app.post('/regional/events/<slug>/comments', endpoint='submit_event_comment')
    def amateur_event_page(slug):
        event = regional_event(db_file, slug)
        if event is None:
            abort(404)
        lineup = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        return discussion_page(event, 'amateur_event_page', 'submit_event_comment', lineup=lineup)


def discussion_page(event, page_endpoint, comment_endpoint, *, thread_key='', article=None, lineup=None):
    """Show or accept comments only after the calling route has resolved a public page."""
    route_values = request.view_args
    slug = route_values['slug']
    identity = [slug, thread_key]
    store = current_app.extensions['regional_discussions']
    signer = URLSafeTimedSerializer(current_app.secret_key, salt='regional-event-comment')
    visitor = session.setdefault('discussion_visitor', token_urlsafe(24))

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
        token = retry_token or signer.dumps([identity, visitor, token_urlsafe(18)])
        notice = ''
        receipt = session.get('discussion_receipt')
        if request.method == 'GET' and receipt and receipt['thread'] == identity:
            notice = receipt['message']
            result = receipt.get('result')
            session.pop('discussion_receipt')
        response = make_response(render_template(
            'amateur_story.html' if article is not None else 'amateur_event.html',
            event=event, event_slug=slug, lineup=lineup, article=article,
            share_path=url_for(page_endpoint, **route_values),
            discussion_is_article=article is not None,
            discussion_action=url_for(comment_endpoint, **route_values, _anchor='discussion'),
            discussion_comments=comments, discussion_csrf=token,
            discussion_notice=notice, discussion_name=name, discussion_body=body,
            discussion_error=error, discussion_unavailable=unavailable, discussion_result=result,
            discussion_newer_url=discussion_url('comments_after', comments[0]) if comments and has_newer else None,
            discussion_older_url=discussion_url('comments_before', comments[-1]) if comments and has_older else None,
        ), status)
        response.cache_control.no_store = True
        return response

    if request.method != 'POST':
        return render_page()

    request.max_content_length = 24576
    request.max_form_parts = 6
    name = request.form.get('display_name', '').strip()
    body = request.form.get('body', '').replace('\r\n', '\n').replace('\r', '\n').strip()
    token = request.form.get('csrf', '')
    try:
        claim = signer.loads(token, max_age=24 * 3600)
    except BadData:
        claim = None
    if not isinstance(claim, list) or len(claim) != 3 or claim[:2] != [identity, visitor]:
        return render_page(name=name, body=body, status=400, result='expired',
                           error='Your comment form expired. Review your comment and submit again.')
    if not name or len(name) > 60 or not name.isprintable():
        return render_page(name=name, body=body, status=422, result='invalid',
                           error='Enter a display name of up to 60 characters on one line.')
    if not body or len(body) > 1200 or '\x00' in body:
        return render_page(name=name, body=body, status=422, result='invalid',
                           error='Enter a comment of up to 1,200 characters.')
    try:
        result = store.submit(slug, name, body, sha256(visitor.encode()).hexdigest(), claim[2],
                              thread_key=thread_key, thread_title=article['title'] if article else '')
    except STORAGE_ERRORS as exc:
        current_app.logger.warning('Comment submission unavailable (%s)', type(exc).__name__)
        return render_page(name=name, body=body, status=503, retry_token=token, result='unavailable',
                           error='We couldn’t confirm your submission. Please try again in a moment.')
    if result == 'rate_limited':
        response = render_page(name=name, body=body, status=429, result='rate_limited',
                               error='You’ve reached the comment limit. Try again in 10 minutes.')
        response.headers['Retry-After'] = '600'
        return response
    if result == 'form_reused':
        return render_page(name=name, body=body, status=409, result='form_reused',
                           error='This form was already used. Submit again to post your new comment.')
    message = 'Your comment is posted.' if result == 'submitted' else 'You already submitted this comment.'
    session['discussion_receipt'] = {
        'thread': identity, 'message': message, 'result': 'posted' if result == 'submitted' else 'duplicate'
    }
    return redirect(discussion_url(), code=303)

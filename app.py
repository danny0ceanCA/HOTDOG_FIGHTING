"""Web app and single-process production launcher."""
import argparse
import logging
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from secrets import token_urlsafe

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, abort, g, render_template, request
from werkzeug.exceptions import HTTPException

from news import aggregate_news, init_db
from amateur_events import (
    AMATEUR_EVENTS, PACIFIC, cached_amateur_events, card_slug, init_amateur_events,
    refresh_amateur_events, refresh_amateur_lineups, regional_event,
)
from amateur_coverage import ARTICLES_BY_EVENT
from regional_editorial import public_articles, published_catalog
from regional_discussion import discussion_page, register_event_discussions
from ai_grouping import init_schema
from ufc_events import init_events, refresh_events, cached_events
from event_coverage import article_feed, event_article_feed, init_coverage, update_event_coverage


def refresh_event_data(db_file, force=False):
    result = refresh_events(db_file, force=force)
    update_event_coverage(db_file)
    return result


def refresh_amateur_data(db_file):
    counts = refresh_amateur_events(db_file)
    refresh_amateur_lineups(db_file)
    return counts


def create_app(db_file=None, discussion_database_url=None):
    app = Flask(__name__)
    app.secret_key = os.getenv('INTERVIEW_SESSION_KEY') or token_urlsafe(32)
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

    @app.template_global()
    def public_share_url(path):
        # Locally published interviews belong to their originating workspace.
        if app.config.get('INTERVIEW_PREVIEW'):
            if '/interviews/' in path or '/preview-interviews/' in path:
                return request.url_root.rstrip('/') + path if app.config.get('LOCAL_INTERVIEW_SQLITE') else None
            parts = path.strip('/').split('/')
            if len(parts) >= 3 and parts[:2] == ['regional', 'events']:
                slug = parts[2]
                if 'local_share_cards' not in g:
                    g.local_share_cards = {}
                if slug not in g.local_share_cards:
                    cards = app.extensions.get('local_regional_cards')
                    g.local_share_cards[slug] = slug.startswith('local-') or bool(
                        cards and (cards.saved_event(slug) or cards.lineup(slug) is not None))
                local_card = g.local_share_cards[slug]
                local_story = (len(parts) == 5 and parts[3] == 'stories' and
                               public_articles(slug).get(parts[4], {}).get('_local_publication'))
                local_interviews = app.extensions.get('local_published_interviews')
                local_coverage = len(parts) == 3 and (
                    public_articles(slug) != ARTICLES_BY_EVENT.get(slug, {}) or
                    (local_interviews and local_interviews(slug)))
                if local_card or local_story or local_coverage:
                    return request.url_root.rstrip('/') + path
        return f'https://hotdogfighting.com{path}'

    @app.errorhandler(HTTPException)
    def error_page(error):
        response = error.get_response()
        if response.mimetype == 'text/html':
            response.set_data(render_template('error.html', navigation_error=error))
        return response

    @app.template_filter('publication_label')
    def publication_label(value):
        day = date.fromisoformat(value) if isinstance(value, str) else value
        return f'{day:%B} {day.day}, {day.year}'

    app.config['DB_FILE'] = str(db_file or os.getenv('DB_FILE') or Path(__file__).with_name('news.db'))
    init_db(app.config['DB_FILE'])
    init_schema(app.config['DB_FILE'])
    init_events(app.config['DB_FILE'])
    init_coverage(app.config['DB_FILE'])
    init_amateur_events(app.config['DB_FILE'])
    register_event_discussions(app, os.getenv('INTERVIEW_DATABASE_URL', '')
                               if discussion_database_url is None else discussion_database_url)

    @app.route('/api/events')
    def events():
        return cached_events(app.config['DB_FILE'])

    @app.route('/')
    def home():
        with closing(sqlite3.connect(app.config['DB_FILE'], timeout=30)) as conn:
            return render_template('home.html',
                mma_articles=article_feed(app.config['DB_FILE'], conn, 'MMA'),
                boxing_articles=article_feed(app.config['DB_FILE'], conn, 'Boxing'))

    @app.get('/amateur')
    @app.get('/amateur/<sport>')
    @app.get('/regional')
    @app.get('/regional/<sport>')
    def amateur(sport='mma'):
        if sport not in AMATEUR_EVENTS:
            abort(404)
        today = datetime.now(PACIFIC).date()
        imported = cached_amateur_events(app.config['DB_FILE'])
        calendars = {}
        for name, starter in AMATEUR_EVENTS.items():
            cards = starter
            if name in imported:
                cards = [dict(card, date=date.fromisoformat(card['date']),
                              end_date=date.fromisoformat(card.get('end_date', card['date'])))
                         for card in imported[name]]
            cards = [dict(card, slug=card_slug(name, card['url'])) for card in cards]
            if 'local_regional_cards' in app.extensions:
                cards = app.extensions['local_regional_cards'].calendar(name, cards)
            cards.sort(key=lambda card: (card['date'], card['name']))
            calendars[name] = {
                'upcoming': [card for card in cards if card.get('end_date', card['date']) >= today],
                'past': [card for card in reversed(cards) if card.get('end_date', card['date']) < today],
                'articles': [],
            }
        for slug, articles in published_catalog().items():
            event = regional_event(app.config['DB_FILE'], slug)
            if event and event['calendar_visible']:
                calendars[event['category']]['articles'].extend(
                    (slug, event['title'], story_slug, article) for story_slug, article in articles.items())
        for calendar in calendars.values():
            calendar['articles'].sort(key=lambda row: row[3].get('published_on') or '', reverse=True)
        return render_template('amateur.html', sport=sport, calendars=calendars)

    @app.get('/amateur/events/<slug>/stories/<story_slug>')
    @app.get('/regional/events/<slug>/stories/<story_slug>')
    @app.post('/regional/events/<slug>/stories/<story_slug>/comments', endpoint='submit_story_comment')
    def amateur_story(slug, story_slug):
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None or story_slug not in event['articles']:
            abort(404)
        return discussion_page(event, 'amateur_story', 'submit_story_comment',
                               thread_key=f'story:{story_slug}', article=event['articles'][story_slug])

    @app.get('/events/<slug>')
    def event_page(slug):
        with closing(sqlite3.connect(app.config['DB_FILE'], timeout=30)) as conn:
            coverage = event_article_feed(app.config['DB_FILE'], conn, slug)
        if coverage is None:
            abort(404)
        event, articles = coverage
        return render_template('event.html', event=event, event_label=event['label'], articles=articles)

    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--init-db', action='store_true', help='Migrate the database and exit')
    parser.add_argument('--refresh', action='store_true', help='Fetch feeds once and exit')
    parser.add_argument('--refresh-events', action='store_true', help='Refresh official UFC event cards and exit')
    parser.add_argument('--refresh-amateur', action='store_true', help='Refresh California amateur calendars and exit')
    parser.add_argument('--events-status', action='store_true', help='Show cached event source status and exit')
    parser.add_argument('--match-events', action='store_true', help='Tag individual articles with cached UFC events and exit')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    app = create_app()
    if args.init_db:
        return
    if args.match_events:
        print(update_event_coverage(app.config['DB_FILE']))
        return
    if args.refresh_amateur:
        counts = refresh_amateur_data(app.config['DB_FILE'])
        print(counts)
        if any(count is None for count in counts.values()):
            raise SystemExit(1)
        return
    if args.refresh_events:
        print(refresh_event_data(app.config['DB_FILE'], force=True))
        return
    if args.events_status:
        import json
        print(json.dumps(cached_events(app.config['DB_FILE']), indent=2, ensure_ascii=False))
        return
    if args.refresh:
        aggregate_news(app.config['DB_FILE'])
        return
    from interview_preview import enable_production_interview_desk, schedule_voice_cutoffs
    from waitress import serve
    enable_production_interview_desk(app)
    scheduler = BackgroundScheduler(timezone='UTC')
    schedule_voice_cutoffs(app, scheduler)
    scheduler.add_job(refresh_event_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(refresh_amateur_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(aggregate_news, 'interval', minutes=int(os.getenv('REFRESH_MINUTES', '90')),
                      args=[app.config['DB_FILE']], next_run_time=datetime.now(timezone.utc),
                      max_instances=1, coalesce=True)
    if publish_interviews := app.extensions.get('publish_scheduled_interviews'):
        scheduler.add_job(publish_interviews, 'interval', seconds=15,
                          next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.start()
    try:
        serve(app, host='0.0.0.0', port=int(os.getenv('PORT', '8000')))
    finally:
        scheduler.shutdown(wait=True)


if __name__ == '__main__':
    main()

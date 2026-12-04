"""Web app and single-process production launcher."""
import argparse
import logging
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, abort, render_template, url_for

from news import aggregate_news, init_db
from amateur_events import (
    PACIFIC, cached_amateur_event, cached_amateur_events, cached_amateur_lineup, card_slug, init_amateur_events,
    refresh_amateur_events, refresh_amateur_lineups,
)
from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE, event_bout_lineup
from ai_grouping import init_schema
from ufc_events import init_events, refresh_events, cached_events
from event_coverage import article_feed, event_article_feed, init_coverage, update_event_coverage

AMATEUR_EVENTS = {
    'mma': [
        {
            'name': 'Battle at the Hive 5',
            'date': date(2026, 12, 11),
            'venue': 'The Hornets Nest at Sacramento State, Sacramento',
            'details': 'First bout at 7 p.m. Pacific · 10 bouts listed',
            'source': 'CAMO bout card',
            'url': 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr',
        },
    ],
    'boxing': [
        {
            'name': 'War in the Bay 2',
            'date': date(2026, 12, 12),
            'venue': 'Stone Boxing, San Jose',
            'details': '',
            'source': 'USA Boxing event listing',
            'url': 'https://usab.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692278',
        },
    ],
}
AMATEUR_SPORTS = {'mma': 'Amateur MMA', 'boxing': 'Amateur Boxing'}
STARTER_CARDS = {card_slug(sport, card['url']): (sport, card)
                 for sport, cards in AMATEUR_EVENTS.items() for card in cards}


def refresh_event_data(db_file, force=False):
    result = refresh_events(db_file, force=force)
    update_event_coverage(db_file)
    return result


def refresh_amateur_data(db_file):
    counts = refresh_amateur_events(db_file)
    refresh_amateur_lineups(db_file)
    return counts


def create_app(db_file=None):
    app = Flask(__name__)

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
            cards = sorted((dict(card, slug=card_slug(name, card['url'])) for card in cards),
                           key=lambda card: (card['date'], card['name']))
            calendars[name] = {
                'upcoming': [card for card in cards if card.get('end_date', card['date']) >= today],
                'past': [card for card in reversed(cards) if card.get('end_date', card['date']) < today],
                'articles': [],
            }
        for slug, articles in ARTICLES_BY_EVENT.items():
            event = regional_event(slug)
            if event:
                calendars[event['category']]['articles'].extend(
                    (slug, event['title'], story_slug, article) for story_slug, article in articles.items())
        return render_template('amateur.html', sport=sport, calendars=calendars)

    def regional_event(slug):
        saved = cached_amateur_event(app.config['DB_FILE'], slug) or STARTER_CARDS.get(slug)
        if saved is None:
            return None
        sport, card = saved
        day = date.fromisoformat(str(card['date']))
        end = date.fromisoformat(str(card.get('end_date', card['date'])))
        curated = COVERAGE.get(slug, {})
        return dict(
            curated, category=sport, sport=AMATEUR_SPORTS[sport],
            title=card['name'], date=day.isoformat(), date_label=day.strftime('%A, %B %d, %Y'),
            end_date=end.isoformat(), end_date_label=end.strftime('%B %d, %Y'),
            venue=curated.get('venue', card['venue']), official_url=card['url'],
            source=card['source'], details=card.get('details'),
            articles=ARTICLES_BY_EVENT.get(slug, {}),
        )

    @app.get('/amateur/events/<slug>')
    @app.get('/regional/events/<slug>')
    def amateur_event_page(slug):
        event = regional_event(slug)
        if event is None:
            abort(404)
        lineup = event_bout_lineup(event, cached_amateur_lineup(app.config['DB_FILE'], slug))
        return render_template('amateur_event.html', event=event, event_slug=slug, lineup=lineup)

    @app.get('/amateur/events/<slug>/stories/<story_slug>')
    @app.get('/regional/events/<slug>/stories/<story_slug>')
    def amateur_story(slug, story_slug):
        event = regional_event(slug)
        if event is None or story_slug not in event['articles']:
            abort(404)
        return render_template('amateur_story.html', event=event, event_slug=slug,
                               share_path=url_for('amateur_story', slug=slug, story_slug=story_slug),
                               article=event['articles'][story_slug])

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
    from interview_preview import enable_production_interview_desk
    from waitress import serve
    enable_production_interview_desk(app)
    scheduler = BackgroundScheduler(timezone='UTC')
    scheduler.add_job(refresh_event_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(refresh_amateur_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(aggregate_news, 'interval', minutes=int(os.getenv('REFRESH_MINUTES', '90')),
                      args=[app.config['DB_FILE']], next_run_time=datetime.now(timezone.utc),
                      max_instances=1, coalesce=True)
    scheduler.start()
    try:
        serve(app, host='0.0.0.0', port=int(os.getenv('PORT', '8000')))
    finally:
        scheduler.shutdown(wait=True)


if __name__ == '__main__':
    main()

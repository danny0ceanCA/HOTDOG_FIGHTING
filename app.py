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
from flask import Flask, abort, g, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException

from news import aggregate_news, init_db
from amateur_events import (
    AMATEUR_EVENTS, NEVADA_CALENDAR_KEYS, PACIFIC, REGIONAL_STATES, cached_amateur_events,
    calendar_bout_counts, calendar_horizon, card_slug, init_amateur_events, lineup_info, refresh_amateur_events,
    refresh_amateur_lineups, refresh_nevada_events, refresh_regional_boxing, regional_event, saved_past_events,
)
from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE, has_final_lineup, supplemental_bouts
from regional_map import STATE_SHAPES, state_edition, state_highlights
from regional_spotlight import Spotlight
from weekly_pages import register_weekly_pages, weekly_spotlight
from regional_editorial import (alias_story_key, public_articles, publication_time, published_catalog,
                                story_origin, without_sources)
from regional_features import STATE_FEATURES, state_feature_stories
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from nationwide_store import NationwideStore, STATES
from fight_sheet import register_fight_sheet
from friday_editions import refresh_weekend_edition
from regional_discussion import discussion_page, register_event_discussions
from regional_poll_routes import register_regional_polls
from event_matchups import lineup_weight, matchup_board
from matchup_videos import MatchupVideos, ufc_lineup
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
    if any(count is not None for count in counts.values()):
        refresh_weekend_edition(db_file, os.getenv('INTERVIEW_DATABASE_URL', ''))
    return counts


def create_app(db_file=None, discussion_database_url=None, *, nationwide_preview=False):
    app = Flask(__name__)
    app.secret_key = os.getenv('INTERVIEW_SESSION_KEY') or token_urlsafe(32)
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

    @app.template_global()
    def public_share_url(path):
        if app.config.get('LOCAL_MATCHUP_PREVIEW') or (app.config.get('INTERVIEW_PREVIEW') and '?matchup=' in path):
            return request.url_root.rstrip('/') + path
        # Locally published interviews belong to their originating workspace.
        if app.config.get('INTERVIEW_PREVIEW'):
            if path.startswith('/regional/friday/') or (path.startswith('/regional/events/') and '/picks/' in path):
                return request.url_root.rstrip('/') + path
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
    regional_database = os.getenv('INTERVIEW_DATABASE_URL', '') if discussion_database_url is None else discussion_database_url
    state_names = STATES if nationwide_preview else REGIONAL_STATES
    if regional_database and os.getenv('NATIONWIDE_ENABLED') == '1':
        nationwide = NationwideStore(regional_database)
        nationwide.initialize()
        nationwide.activate_saved_promoter_contacts(datetime.now(PACIFIC).date().isoformat())
        app.extensions['nationwide'] = nationwide
        app.config['NATIONWIDE_ENABLED'] = True
        state_names = STATES
    app.jinja_env.globals['regional_state_names'] = state_names
    spotlight = Spotlight(app, regional_database)
    app.extensions['regional_spotlight'] = spotlight
    register_weekly_pages(app)
    register_event_discussions(app, regional_database)
    app.extensions['matchup_videos'] = MatchupVideos(app.config['DB_FILE'], regional_database)
    app.add_template_global(matchup_board)
    app.add_template_filter(lineup_weight)
    register_regional_polls(app, regional_database)
    register_fight_sheet(app, regional_database)

    @app.route('/api/events')
    def events():
        return cached_events(app.config['DB_FILE'])

    @app.route('/')
    def home():
        with closing(sqlite3.connect(app.config['DB_FILE'], timeout=30)) as conn:
            return render_template('home.html',
                mma_articles=article_feed(app.config['DB_FILE'], conn, 'MMA'),
                boxing_articles=article_feed(app.config['DB_FILE'], conn, 'Boxing'))

    def regional_calendar_cards(db_file, imported, state, archive_before=None):
        state_cards = {name: [] for name in AMATEUR_EVENTS}
        slugs = {slug for slug, seed in COVERAGE.items() if seed.get('state') == state
                 and (state != 'ca' or seed.get('calendar_pilot'))}
        if state != 'ca':
            keys = NEVADA_CALENDAR_KEYS if state == 'nv' else (state + '-usab',)
            slugs.update(card['slug'] for key in keys for card in imported.get(key, ()))
        if 'nationwide_cards' in g:
            slugs.update(slug for slug, (_, card) in g.nationwide_cards.items() if card['state'] == state)
        for slug in slugs:
            event = regional_event(db_file, slug)
            if event and event['calendar_visible'] and event['state'] == state:
                state_cards[event['category']].append(dict(
                    name=event['title'], slug=slug, date=date.fromisoformat(event['date']),
                    end_date=date.fromisoformat(event['end_date']), venue=event['venue'],
                    details=event['details'], url=event['official_url'], source=event['source'],
                    verification=event.get('verification'),
                ))
        past_listings = []
        for name, starter in AMATEUR_EVENTS.items():
            if state == 'ca':
                cards = starter
                if name in imported:
                    cards = [dict(card, date=date.fromisoformat(card['date']),
                                  end_date=date.fromisoformat(card.get('end_date', card['date'])))
                             for card in imported[name]]
                cards = [dict(card, slug=card_slug(name, card['url'])) for card in cards]
                if 'nationwide_cards' in g:
                    cards = [card for card in cards if card['slug'] not in g.nationwide_cards]
                if archive_before is not None:
                    # Check past California listings against their saved pages before displaying them.
                    past_listings.extend((name, card) for card in cards
                                         if card.get('end_date', card['date']) < archive_before)
                    cards = [card for card in cards if card.get('end_date', card['date']) >= archive_before]
                imported_slugs = {card['slug'] for card in cards}
                cards.extend(card for card in state_cards[name] if card['slug'] not in imported_slugs)
                state_cards[name] = cards
        if archive_before is not None:
            seen = slugs | {card['slug'] for cards in state_cards.values() for card in cards}
            seen.update(g.get('nationwide_cards', {}))
            for sport, card in saved_past_events(db_file, state, archive_before, past_listings):
                if card['slug'] not in seen:
                    state_cards[sport].append(card)
        if state == 'ca' and 'local_regional_cards' in app.extensions:
            for sport, cards in state_cards.items():
                state_cards[sport] = app.extensions['local_regional_cards'].calendar(sport, cards)
        return {name: [card for card in cards if card['slug'] not in REGIONAL_EVENT_ALIASES
                       and card.get('calendar_visible', True) and not card.get('duplicate_of')]
                for name, cards in state_cards.items()}

    @app.get('/amateur')
    @app.get('/amateur/<sport>')
    @app.get('/regional')
    @app.get('/regional/<sport>')
    @app.get('/regional/states/<state>', endpoint='regional_state')
    def amateur(sport='mma', state=None):
        state_page = state is not None
        if state_page:
            sport = request.args.get('sport', 'mma')
            if sport == 'all':
                sport = 'mma'  # Older shared links open the default sport.
        else:
            state = request.args.get('state', 'ca')
        if sport not in AMATEUR_EVENTS or state not in state_names:
            abort(404)
        today = datetime.now(PACIFIC).date()
        horizon = calendar_horizon(today)
        db_file = app.config['DB_FILE']
        imported = cached_amateur_events(db_file)
        if nationwide := app.extensions.get('nationwide'):
            g.nationwide_cards = nationwide.cards()
            g.nationwide_lineups = nationwide.lineups()
            g.nationwide_articles = nationwide.articles()
        if request.path == '/regional' and 'state' not in request.args:
            highlights = {}
            for code in state_names:
                cards = regional_calendar_cards(db_file, imported, code)
                highlights[code] = state_highlights(db_file, cards, today, horizon)
            return render_template('regional_map.html', highlights=highlights, shapes=STATE_SHAPES,
                                   today=today, through=horizon, featured_stories=spotlight.featured(),
                                   weekly=weekly_spotlight(app))
        calendars = {}
        events = {}
        cards_by_sport = regional_calendar_cards(db_file, imported, state, archive_before=today if state_page else None)
        checks = nationwide.lineup_checks(state=state) if nationwide else {}
        for name, cards in cards_by_sport.items():
            counts = calendar_bout_counts(db_file, [card['slug'] for card in cards])
            for card in cards:
                card['bout_count'] = counts[card['slug']]
                curated = COVERAGE.get(card['slug'], {})
                if curated:
                    archived_count = len(curated.get('archived_lineup', ()))
                    if has_final_lineup(curated):
                        card['bout_count'] = archived_count
                    else:
                        card['bout_count'] = card['bout_count'] or archived_count
                    card['bout_count'] += len(supplemental_bouts(curated))
                if (card.get('end_date') or card['date']) >= today:
                    card['lineup_info'] = lineup_info(card['slug'], card['bout_count'], checks)
                events[card['slug']] = (name, card['name'], card['venue'])
            cards.sort(key=lambda card: (card['date'], card['name']))
            calendars[name] = {
                'upcoming': [card for card in cards if card.get('end_date', card['date']) >= today
                             and card['date'] <= horizon],
                'later': [card for card in cards if card['date'] > horizon],
                'past': [card for card in reversed(cards) if card.get('end_date', card['date']) < today],
                'coverage': [],
            }
        stories = [
            dict(event_slug=slug, story_slug=key, title=article['title'], kind=article['type'],
                 published_on=article.get('published_on'), published_at=article.get('published_at'),
                 summary=article.get('summary'),
                 interview=False, path=url_for('amateur_story', slug=slug, story_slug=key))
            for slug, articles in published_catalog().items() for key, article in articles.items()
        ]
        if 'regional_interview_feed' in app.extensions:
            stories.extend(app.extensions['regional_interview_feed']())
        if state_page:
            stories.extend(app.extensions['matchup_videos'].regional_interviews(state))
        for story in state_feature_stories():
            if story['state'] == state:
                calendars[story['sport']]['coverage'].append(story)
        for story in stories:
            slug = story['event_slug']
            if category := story.get('coverage_sport'):
                if state == story.get('coverage_state', 'ca'):
                    calendars[category]['coverage'].append(story)
                continue
            if slug not in events:
                # Published stories can outlive their listing in the upcoming/recent calendar.
                event = regional_event(db_file, slug)
                events[slug] = None
                if event and event['calendar_visible'] and event['state'] == state:
                    events[slug] = (event['category'], event['title'], event['venue'])
            if events[slug]:
                category, title, venue = events[slug]
                calendars[category]['coverage'].append(dict(story, event_title=title, venue=venue))
        for calendar in calendars.values():
            for story in calendar['coverage']:
                story['summary'] = without_sources(story.get('summary'))
            calendar['coverage'].sort(
                key=lambda story: (publication_time(story).astimezone(timezone.utc), story['path']), reverse=True)
        if state_page:
            edition = state_edition(state, state_names[state], calendars, today)
            shape = next(shape for shape in STATE_SHAPES if shape['code'] == state)
            return render_template('regional_state.html', regional_state=state, sport=sport,
                                   state_name=state_names[state], shape=shape, edition=edition)
        return render_template('amateur.html', sport=sport, calendars=calendars,
                               regional_state=state, state_name=state_names[state],
                               horizon=horizon)

    @app.get('/amateur/events/<slug>/stories/<story_slug>')
    @app.get('/regional/events/<slug>/stories/<story_slug>')
    @app.post('/regional/events/<slug>/stories/<story_slug>/comments', endpoint='submit_story_comment')
    def amateur_story(slug, story_slug):
        if canonical := REGIONAL_EVENT_ALIASES.get(slug):
            target = alias_story_key(slug, story_slug)
            if not target:
                abort(404)
            if request.method == 'POST':
                return redirect(url_for('submit_story_comment', slug=canonical, story_slug=target), code=307)
            paging = {key: request.args[key] for key in ('comments_before', 'comments_after', 'comments_page')
                      if key in request.args}
            return redirect(url_for('amateur_story', slug=canonical, story_slug=target, **paging), code=301)
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None or story_slug not in event['articles']:
            abort(404)
        owner, original = story_origin(slug, story_slug)
        return discussion_page(event, 'amateur_story', 'submit_story_comment',
                               thread_slug=owner, thread_key=f'story:{original}', article=event['articles'][story_slug])

    @app.get('/regional/features/<slug>')
    @app.post('/regional/features/<slug>/comments', endpoint='submit_feature_comment')
    def regional_feature(slug):
        article = STATE_FEATURES.get(slug)
        if article is None:
            abort(404)
        return discussion_page(None, 'regional_feature', 'submit_feature_comment',
                               thread_key=f'story:{slug}', article=article)

    @app.get('/events/<slug>')
    def event_page(slug):
        with closing(sqlite3.connect(app.config['DB_FILE'], timeout=30)) as conn:
            coverage = event_article_feed(app.config['DB_FILE'], conn, slug)
        if coverage is None:
            abort(404)
        event, articles = coverage
        lineup = ufc_lineup(event)
        stories = [(str(i), dict(a, type=a.get('publisher') or 'Story', external=True))
                   for i, a in enumerate(articles)]
        board = matchup_board(event, slug, lineup, stories, ufc=True)
        return render_template('event.html', event=event, event_label=event['label'], articles=articles,
                               board=board, lineup=lineup)

    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--init-db', action='store_true', help='Migrate the database and exit')
    parser.add_argument('--refresh', action='store_true', help='Fetch feeds once and exit')
    parser.add_argument('--refresh-events', action='store_true', help='Refresh official UFC event cards and exit')
    parser.add_argument('--refresh-amateur', action='store_true', help='Refresh California amateur calendars and exit')
    parser.add_argument('--refresh-nevada', action='store_true', help='Refresh Nevada fight calendars and exit')
    parser.add_argument('--refresh-regional-boxing', action='store_true', help='Refresh the additional pilot state boxing calendars and exit')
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
    if args.refresh_nevada or args.refresh_regional_boxing:
        refresh = refresh_nevada_events if args.refresh_nevada else refresh_regional_boxing
        counts = refresh(app.config['DB_FILE'])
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
    spotlight = app.extensions['regional_spotlight']
    if spotlight.selection() is None:
        spotlight.save([
            '/regional/events/ut-fierce-fc-55/stories/talon-carvalho-three-opponents-fierce-55',
        ], expected=None)
    scheduler = BackgroundScheduler(timezone='UTC')
    schedule_voice_cutoffs(app, scheduler)
    scheduler.add_job(refresh_event_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(refresh_amateur_data, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(refresh_nevada_events, 'interval', hours=6, args=[app.config['DB_FILE']],
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.add_job(refresh_regional_boxing, 'interval', hours=6, args=[app.config['DB_FILE']],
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

"""Filterable Regional records inside the private Interview Desk."""

from datetime import datetime
import json

from flask import abort, g, redirect, render_template, request, url_for

from amateur_events import PACIFIC, regional_event
from regional_editorial import publication_time, published_catalog


TABS = {'events': ('Events', 'Event', 'Date', 'Venue'),
        'promoters': ('Promoters', 'Promoter contact', 'Last contact', 'Event'),
        'coverage': ('Coverage', 'Article', 'Published', 'Type')}
PAGE_SIZE = 30


def event_records(app, cards):
    today = datetime.now(PACIFIC).date().isoformat()
    for slug in cards:
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None:
            continue
        if not event['calendar_visible']:
            status = 'Unlisted'
        elif event['end_date'] < today:
            status = 'Past'
        else:
            status = 'Upcoming'
        yield dict(title=event['title'], state=event['state'], date=event['date'],
                   context=event['venue'], status=status, sport=event['category'],
                   url=url_for('interview_desk', event=slug))


def promoter_records(nationwide):
    if not nationwide:
        return
    for slug, email, _, raw in nationwide.outreach():
        card = json.loads(raw)
        yield dict(title=email, state=card['state'], date='', context=card['name'],
                   status='Ready for outreach', url=url_for('interview_desk', event=slug))
    for slug, email, _, raw, _, sent, replied, _ in nationwide.outreach_history():
        card = json.loads(raw)
        contacted = replied or sent
        yield dict(title=email, state=card['state'], context=card['name'],
                   date=datetime.fromtimestamp(contacted, PACIFIC).date().isoformat() if contacted else '',
                   status='Reply received' if replied else 'Awaiting reply' if sent else 'Queued',
                   url=url_for('interview_desk', event=slug))


def coverage_records(app):
    selected = set(app.extensions['regional_spotlight'].selection() or [])
    events = {}

    def row(slug, title, kind, date, path, stamp):
        if slug not in events:
            events[slug] = regional_event(app.config['DB_FILE'], slug)
        state = events[slug]['state'] if events[slug] else ''
        return dict(title=title, state=state, date=date or '', context=kind, url=path, stamp=stamp,
                    status='Spotlight' if path in selected else 'Published')

    catalog = published_catalog()
    for slug, articles in catalog.items():
        for key, article in articles.items():
            path = url_for('amateur_story', slug=slug, story_slug=key)
            yield row(slug, article['title'], article['type'], article.get('published_on'), path, publication_time(article))
    if feed := app.extensions.get('regional_interview_feed'):
        for article in feed():
            yield row(article['event_slug'], article['title'], article['kind'],
                      article.get('published_on'), article['path'], publication_time(article))


def register_records_desk(app, owner_signed_in, get_cards):
    @app.get('/interview-desk/records')
    def desk_regional_records():
        if not owner_signed_in():
            return redirect(url_for('interview_login', next='records'))
        tab = request.args.get('tab', 'events')
        if tab not in TABS:
            abort(404)
        nationwide = app.extensions.get('nationwide')
        if nationwide and tab != 'promoters':
            g.nationwide_cards = nationwide.cards()
            g.nationwide_articles = nationwide.articles()
        if tab == 'events':
            records = event_records(app, get_cards())
        elif tab == 'promoters':
            records = promoter_records(nationwide)
        else:
            records = coverage_records(app)

        rows = sorted(records, key=lambda item: (item.get('stamp', item['date']), item['title']), reverse=True)
        names = app.jinja_env.globals['regional_state_names']
        available_states = sorted({row['state'] for row in rows if row['state']},
                                  key=lambda code: names.get(code, code))
        statuses = sorted({row['status'] for row in rows})
        state = request.args.get('state', '')
        status = request.args.get('status', '')
        query = request.args.get('q', '').strip()[:150]
        matches = [
            row for row in rows
            if (not state or row['state'] == state) and (not status or row['status'] == status)
            and query.casefold() in ' '.join((row['title'], row['context'], names.get(row['state'], ''),
                                            row.get('sport', ''), row['date'], row['status'])).casefold()
        ]
        page = min(max(1, request.args.get('page', 1, type=int)), max(1, (len(matches) + PAGE_SIZE - 1) // PAGE_SIZE))
        start = (page - 1) * PAGE_SIZE
        return render_template('local_desk.html', view='records', tab=tab, tabs=TABS,
                               rows=matches[start:start + PAGE_SIZE], total=len(matches),
                               names=names, states=available_states, statuses=statuses,
                               state=state, status=status, query=query, page=page,
                               has_next=start + PAGE_SIZE < len(matches), outreach_enabled=bool(nationwide))

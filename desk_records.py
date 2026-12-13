"""Filterable Regional records inside the private Interview Desk."""

from datetime import datetime, timezone
import json
from time import time

from flask import abort, g, redirect, render_template, request, url_for

from amateur_events import PACIFIC, regional_event
from interview_storage import STANDALONE_SLUG
from nationwide_store import OUTREACH_FOLLOW_UP_SECONDS, STATES
from regional_editorial import publication_time, published_catalog


TABS = {'events': ('Events', 'Event', 'Date', 'Venue'),
        'promoters': ('Promoters', 'Promoter contact', 'Last contact', 'Events'),
        'interviews': ('Interviews', 'Participant', 'Invited', 'Event'),
        'coverage': ('Coverage', 'Article', 'Published', 'Type')}
PAGE_SIZE = 30
RECORD_ENDPOINTS = {tab: 'desk_' + tab for tab in TABS}
OUTREACH_STAGES = ('Follow-up due', 'Ready', 'Claimed', 'Awaiting reply', 'Replied', 'Archived')
NEEDS_CONTACT = 'Needs contact'


def outreach_rows(store, now, slug=None):
    if not store:
        return []
    today = datetime.fromtimestamp(now, PACIFIC).date().isoformat()
    rows = []
    for key, email, payload, claimed, sent, replied, note, followed_up in store.outreach_records(slug):
        card = json.loads(payload)
        active = card.get('calendar_visible', True) and card['date'] >= today
        if replied:
            stage = 'Replied'
        elif not active:
            stage = 'Archived'
        elif sent:
            stage = 'Follow-up due' if now - (followed_up or sent) >= OUTREACH_FOLLOW_UP_SECONDS else 'Awaiting reply'
        else:
            stage = 'Claimed' if claimed else 'Ready'
        rows.append(dict(slug=key, email=email, title=card['name'], date=card['date'],
                         state=card['state'], stage=stage, active=active, sent=sent, replied=replied,
                         note=note or '', followed_up=followed_up,
                         due_date=datetime.fromtimestamp((followed_up or sent) + OUTREACH_FOLLOW_UP_SECONDS,
                                                         PACIFIC).date().isoformat() if sent else ''))
    return sorted(rows, key=lambda row: (OUTREACH_STAGES.index(row['stage']), row['date'], row['title']))


def preload_cards(nationwide):
    if nationwide:
        g.nationwide_cards = nationwide.cards()
        g.nationwide_articles = nationwide.articles()


def event_records(app, cards, *, state='', sport=''):
    today = datetime.now(PACIFIC).date().isoformat()
    for slug in cards:
        event = regional_event(app.config['DB_FILE'], slug)
        if event is None or (state and event['state'] != state) or (sport and event['category'] != sport):
            continue
        if not event['calendar_visible']:
            status = 'Unlisted'
        elif event['end_date'] < today:
            status = 'Past'
        else:
            status = 'Upcoming'
        yield dict(slug=slug, title=event['title'], state=event['state'], date=event['date'],
                   end_date=event['end_date'],
                   context=event['venue'], status=status, sport=event['category'],
                   url=url_for('desk_event_workspace', event_slug=slug))


def promoter_records(outreach):
    contacts = {}
    for _, email, raw, _, sent, replied, _, followed_up in outreach:
        card = json.loads(raw)
        contacts.setdefault((email.casefold(), card['state']), []).append(
            (card['name'], replied or followed_up or sent or 0, sent, replied))
    for (email, state), history in contacts.items():
        latest = max(entry[1] for entry in history)
        replied = sum(bool(entry[3]) for entry in history)
        sent = sum(bool(entry[2]) for entry in history)
        yield dict(title=email, state=state, context=f"{len(history)} event{'s' if len(history) != 1 else ''}",
                   search=' '.join(entry[0] for entry in history),
                   date=datetime.fromtimestamp(latest, PACIFIC).date().isoformat() if latest else '',
                   status=f'{replied} replied · {sent} sent', url=url_for('desk_events', state=state, q=email))


def promoter_directory(app, nationwide, get_cards, state, missing_only):
    if not nationwide:
        return (), None
    outreach = nationwide.outreach_records()
    contacts = {row[0] for row in outreach}
    preload_cards(nationwide)
    slugs = dict.fromkeys([*get_cards(), *g.nationwide_cards])
    upcoming = [row for row in event_records(app, slugs)
                if row['status'] == 'Upcoming' and (not state or row['state'] == state)]
    missing = [row for row in upcoming if row['slug'] not in contacts]
    if missing_only:
        rows = [dict(row, status='No email on file') for row in missing]
    else:
        rows = promoter_records(outreach)
    return rows, (len(upcoming) - len(missing), len(upcoming))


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


def interview_status(kind, status, expires, revoked, now):
    if revoked:
        return 'Revoked'
    if kind != 'demo' and status == 'Invited' and expires <= now:
        return 'Expired'
    return status or 'Unknown'


def interview_records(app, get_interviews):
    events = {}
    now = datetime.now(timezone.utc)
    for slug, name, kind, status, invited, expires, revoked, _ in get_interviews():
        standalone = slug == STANDALONE_SLUG
        if not standalone and slug not in events:
            events[slug] = regional_event(app.config['DB_FILE'], slug)
        event = events.get(slug)
        url = (url_for('standalone_desk') if standalone else
               url_for('desk_event_workspace', event_slug=slug, _anchor='drafts')) if standalone or event else ''
        yield dict(title=name or '(Unnamed)', state=event['state'] if event else '',
                   date=invited[:10] if invited else '', stamp=invited or '',
                   context='Standalone' if standalone else (event['title'] if event else slug),
                   search=kind, label=kind.capitalize(), url=url,
                   status=interview_status(kind, status, expires, revoked, now))


def register_records_desk(app, owner_signed_in, get_cards, get_interviews):
    def records(tab):
        if not owner_signed_in():
            return redirect(url_for('interview_login', next=tab if tab in TABS else 'records'))
        if tab not in TABS:
            abort(404)
        nationwide = app.extensions.get('nationwide')
        state = request.args.get('state', '').strip().casefold()
        contact_view = request.args.get('contacts', '') if tab == 'promoters' else ''
        contact_view = 'missing' if contact_view == 'missing' else ''
        contact_coverage = None
        stage = request.args.get('stage', '') if tab == 'events' else ''
        if tab != 'promoters':
            preload_cards(nationwide)
        if tab == 'events':
            contacts = {row['slug']: row for row in outreach_rows(nationwide, int(time()))}
            slugs = dict.fromkeys([*get_cards(), *g.get('nationwide_cards', {})])
            records = []
            for row in event_records(app, slugs):
                contact = contacts.get(row['slug'])
                row['outreach'] = contact
                row['stage'] = contact['stage'] if contact else (
                    NEEDS_CONTACT if row['status'] == 'Upcoming' else '')
                if row['stage'] == NEEDS_CONTACT and row['slug'] in g.get('nationwide_cards', {}):
                    row['contact_form'] = url_for('desk_lineup_request', slug=row['slug'], _anchor='save-contact')
                row['search'] = contact['email'] if contact else ''
                records.append(row)
        elif tab == 'promoters':
            records, contact_coverage = promoter_directory(app, nationwide, get_cards, state, bool(contact_view))
        elif tab == 'interviews':
            records = interview_records(app, get_interviews)
        else:
            records = coverage_records(app)

        rows = sorted(records, key=lambda item: (item.get('stamp', item['date']), item['title']), reverse=True)
        if tab == 'events':
            upcoming = sorted((row for row in rows if row['status'] == 'Upcoming'),
                              key=lambda row: (row['date'], row['title']))
            rows = upcoming + [row for row in rows if row['status'] != 'Upcoming']
        elif contact_view:
            rows.sort(key=lambda row: (row['date'], row['title']))
        names = app.jinja_env.globals['regional_state_names']
        if tab == 'promoters':
            names = STATES
            available_states = sorted(STATES, key=STATES.get)
        else:
            available_states = sorted({row['state'] for row in rows if row['state']},
                                      key=lambda code: names.get(code, code))
        statuses = sorted({row['status'] for row in rows})
        status = request.args.get('status', '') if tab != 'promoters' else ''
        sport = request.args.get('sport', '') if tab != 'promoters' else ''
        sports = sorted({row['sport'] for row in rows if row.get('sport')})
        query = request.args.get('q', '').strip()[:150]
        matches = [
            row for row in rows
            if (not state or row['state'] == state) and (not status or row['status'] == status)
            and (not sport or row.get('sport') == sport)
            and (not stage or row['stage'] == stage)
            and query.casefold() in ' '.join((row['title'], row['context'], row.get('search', ''), names.get(row['state'], ''),
                                            row.get('sport', ''), row['date'], row['status'])).casefold()
        ]
        page = min(max(1, request.args.get('page', 1, type=int)), max(1, (len(matches) + PAGE_SIZE - 1) // PAGE_SIZE))
        start = (page - 1) * PAGE_SIZE
        return render_template('local_desk.html', view='records', tab=tab, tabs=TABS,
                               rows=matches[start:start + PAGE_SIZE], total=len(matches),
                               names=names, states=available_states, statuses=statuses,
                               state=state, status=status, sport=sport, sports=sports, query=query, page=page,
                               stage=stage, outreach_stages=(*OUTREACH_STAGES[:-1], NEEDS_CONTACT, OUTREACH_STAGES[-1]),
                               contact_view=contact_view, contact_coverage=contact_coverage,
                               endpoint=RECORD_ENDPOINTS[tab],
                               has_next=start + PAGE_SIZE < len(matches), outreach_enabled=bool(nationwide))

    @app.get('/interview-desk/records')
    def desk_regional_records():
        if not owner_signed_in():
            return redirect(url_for('interview_login', next='records'))
        return records(request.args.get('tab', 'events'))

    for tab, endpoint in RECORD_ENDPOINTS.items():
        app.add_url_rule('/interview-desk/' + tab, endpoint=endpoint, view_func=records, defaults={'tab': tab})

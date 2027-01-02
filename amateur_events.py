"""Import official Regional fight calendars into a local cache."""
import json
import logging
import re
import sqlite3
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urljoin, urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from flask import current_app, g, has_app_context

from amateur_coverage import (
    COVERAGE, COVERAGE_BY_CARD_URL, has_final_lineup, research_promoter_bouts, supplemental_bouts,
)
from nevada_calendar import nsac_feed, parse_nsac_calendar
from promoter_lineups import FIGHT_CARDS
from regional_event_aliases import ALIASES_BY_EVENT, REGIONAL_EVENT_ALIASES
from regional_consolidation import FURY_128, FURY_SECTIONS, PROMOTER_PAGES, corrected_listing, public_links
from regional_sources import REGIONAL_SOURCES, REGIONAL_STATES
from regional_editorial import public_articles
from ufc_events import fetch_html

log = logging.getLogger(__name__)
CAMO_URL = 'https://camomma.org/events'
MAX_CAMO_CALENDAR_PAGES = 20
BOXING_URL = ('https://usaboxing.webpoint.us/wp15/Events2/Events-wp.php'
              '?evtc_CategoryGroup=Sanctioned+Event&evt_State=CA&FRM=Y&RF=ST')
NV_BOXING_URL = BOXING_URL.replace('evt_State=CA', 'evt_State=NV')
NEVADA_CALENDAR_KEYS = ('nv-usab', 'nv-nsac-professional', 'nv-nsac-amateur')
PACIFIC = ZoneInfo('America/Los_Angeles')
RECENT_PAST_DAYS = 45


def card_slug(sport, url):
    if url in COVERAGE_BY_CARD_URL:
        return COVERAGE_BY_CARD_URL[url]
    source = urlsplit(url)
    if sport == 'boxing':
        return f"boxing-{parse_qs(source.query)['EventID'][0]}"
    return f"mma-{source.path.rsplit('/', 1)[-1]}"


AMATEUR_EVENTS = {
    'mma': [
        {
            'name': 'Battle at the Hive 5',
            'date': date(2026, 12, 11),
            'starts_at': '2026-12-11T18:00:00-08:00',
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
NEW_REGIONAL_STATES = {'or': 'Oregon', 'wa': 'Washington', 'id': 'Idaho', 'ut': 'Utah', 'az': 'Arizona'}
STARTER_CARDS = {card_slug(sport, card['url']): (sport, card)
                 for sport, cards in AMATEUR_EVENTS.items() for card in cards}


def _camo_page(html):
    soup = BeautifulSoup(html, 'html.parser')
    events = {}
    for row in soup.select('a[href^="/events/"]'):
        path = row['href']
        if not re.fullmatch(r'/events/[a-z0-9-]+', path):
            continue
        columns = row.find_all('div', recursive=False)
        if len(columns) != 3:
            continue
        calendar, summary, classification = columns
        fields = [p.get_text(' ', strip=True) for p in summary.find_all('p', recursive=False)]
        if len(fields) != 2 or not fields[1].endswith(', CA'):
            continue
        level = classification.select_one('[data-slot="badge"]')
        level = level.get_text(' ', strip=True).lower() if level else ''
        if level not in ('amateur', 'pro am'):
            continue
        day = datetime.strptime(calendar.get_text(' ', strip=True), '%b %d %Y').date()
        url = urljoin(CAMO_URL, path)
        events[url] = dict(name=fields[0], date=day.isoformat(), venue=fields[1],
                           details='Pro-am card' if level == 'pro am' else '',
                           url=url, source='CAMO bout card')
    if not events:
        raise ValueError('No California events found in CAMO listing')
    next_link = soup.find('a', string=lambda label: label and label.strip() == 'Next')
    return list(events.values()), next_link.get('href', '') if next_link else None


def parse_camo(html):
    return _camo_page(html)[0]


def fetch_camo_calendar():
    cards = []
    url = CAMO_URL
    for number in range(1, MAX_CAMO_CALENDAR_PAGES + 1):
        events, next_href = _camo_page(fetch_html(url))
        cards.extend(events)
        if next_href is None:
            return cards
        url = f'{CAMO_URL}?page={number + 1}'
        if urljoin(CAMO_URL, next_href) != url:
            raise ValueError('Unexpected CAMO upcoming calendar page')
    raise ValueError('CAMO upcoming calendar exceeded the page limit')


def parse_usa_boxing(html, state='CA'):
    soup = BeautifulSoup(html, 'html.parser')
    rows = soup.select('.card-body .card-title a')
    if not rows:
        if soup.find(string=lambda text: text and text.strip() == 'No events match this search criteria.'):
            return []
        raise ValueError('No event cards found in the USA Boxing calendar')
    events = {}
    for anchor in rows:
        path = anchor.get('href', '')
        if not re.fullmatch(r'/wp15/Events2/ViewEvt-wp\.php\?EventID=\d+', path):
            continue
        summary = anchor.parent.find_next_sibling('p')
        if not summary:
            continue
        text = summary.get_text(' ', strip=True)
        venue = re.search(rf'\(([^()]+,\s*{re.escape(state)})\)$', text, re.I)
        if not venue:
            continue
        if text == venue[0]:
            # WebPoint lists some announced events before assigning a date.
            continue
        days = re.match(r'^(\d{1,2}/\d{1,2}/\d{4})(?:\s*-\s*(\d{1,2}/\d{1,2}/\d{4}))?', text)
        if not days:
            raise ValueError('Invalid date on a USA Boxing event')
        start = datetime.strptime(days[1], '%m/%d/%Y').date()
        end = datetime.strptime(days[2], '%m/%d/%Y').date() if days[2] else start
        url = urljoin(BOXING_URL, path)
        events[url] = dict(name=anchor.get_text(' ', strip=True), date=start.isoformat(),
                           end_date=end.isoformat(), venue=venue[1], details='',
                           url=url, source='USA Boxing event listing')
    return list(events.values())


def parse_camo_lineup(html):
    return _camo_bouts(BeautifulSoup(html, 'html.parser'))


def _camo_start(soup):
    """Read only the When panel. The separate weigh-in has its own date and clock."""
    label = next((p for p in soup.find_all('p') if p.get_text(strip=True) == 'When'), None)
    if label is None:
        return None
    fields = [' '.join(p.stripped_strings) for p in label.find_next_siblings('p')]
    if not fields:
        return None
    try:
        day = datetime.strptime(fields[0], '%A, %B %d, %Y').date()
    except ValueError:
        return None
    clock = next((m[1] for field in fields[1:]
                  if (m := re.fullmatch(r'Starts\s+(\d{1,2}:\d{2}\s+[AP]M)', field, re.I))), None)
    when = None
    if clock:
        try:
            when = datetime.combine(day, datetime.strptime(clock, '%I:%M %p').time(), PACIFIC).isoformat()
        except ValueError:
            pass
    return day.isoformat(), when


def _camo_bouts(soup):
    if not soup.select_one('h1'):
        raise ValueError('Missing CAMO event heading')
    if not any(heading.get_text(strip=True) == 'Bout Card' for heading in soup.select('h2')):
        # A dated event can withdraw its lineup. A bare page heading alone
        # cannot establish which event (or revision) we actually received.
        if not _camo_start(soup):
            raise ValueError('Missing CAMO schedule and bout section')
        return []

    # CAMO streams some corners separately from the bout row. Match the
    # segment to its placeholder using the IDs in React's insertion call.
    segments = {}
    for script in soup.find_all('script'):
        for segment, placeholder in re.findall(
                r'\$RS\("(S:[a-z0-9]+)",\s*"(P:[a-z0-9]+)"\)', script.get_text()):
            segments[placeholder] = soup.find(id=segment)

    bouts = {}
    found_bout = False
    for row in soup.select('[data-slot="card"]'):
        lines = [tag.get_text(' ', strip=True) for tag in row.select('p')]
        number = next((line[5:] for line in lines if re.fullmatch(r'Bout \d+', line)), '')
        if not number:
            continue
        found_bout = True
        for placeholder in row.select('template[id]'):
            segment = segments.get(placeholder['id'])
            if segment is not None:
                placeholder.replace_with(*segment.contents)
        corners = [row.select_one(f'[title="{corner} Corner"]') for corner in ('Red', 'Blue')]
        if any(corner is None for corner in corners):
            raise ValueError('Incomplete CAMO bout row')
        red, blue = [corner.get_text(' ', strip=True) for corner in corners]
        if not red or not blue:
            raise ValueError('Missing CAMO fighter name')
        if {red.casefold(), blue.casefold()} & {'tba', 'tbd', 'to be announced', 'opponent tbd'}:
            continue
        details = [line for line in lines if re.match(r'^\d+(?:\.\d+)? lbs?\b', line)]
        details.extend(badge.get_text(' ', strip=True) for badge in row.select('[data-slot="badge"]'))
        number = int(number)
        if number in bouts:
            raise ValueError('Duplicate CAMO bout number')
        bout = dict(number=number, red=red, blue=blue, details=' · '.join(details))
        for side, corner in zip(('red', 'blue'), corners):
            fighter = {}
            link = corner.find_parent('a', href=re.compile(r'^/fighters/[a-f0-9-]+$'))
            if link:
                fighter['url'] = urljoin(CAMO_URL, link['href'])
            meta = next((line for line in corner.find_next_siblings('p', class_='text-muted-foreground')
                         if 'italic' not in line.get('class', ())), None)
            if meta and (match := re.fullmatch(r'(.*?)\s*(\d+[–-]\d+[–-]\d+)', meta.get_text(' ', strip=True))):
                fighter['record'] = match[2]
                fighter['hometown'] = match[1].strip(' ·')
            if fighter:
                bout[side + '_fighter'] = fighter
        bouts[number] = bout
    if not found_bout and soup.select('[title$=" Corner"]'):
        raise ValueError('No CAMO bout rows found')
    return [bouts[number] for number in sorted(bouts)]


def init_amateur_events(db_file):
    with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('''CREATE TABLE IF NOT EXISTS amateur_event_cache (
            sport TEXT PRIMARY KEY, events_json TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS amateur_event_pages (
            slug TEXT PRIMARY KEY, sport TEXT NOT NULL, event_json TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS amateur_bout_lineups (
            slug TEXT PRIMARY KEY, bouts_json TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS amateur_event_starts (
            slug TEXT PRIMARY KEY, event_date TEXT NOT NULL, starts_at TEXT)''')
        for sport, events in conn.execute('SELECT sport, events_json FROM amateur_event_cache'):
            conn.executemany('INSERT OR IGNORE INTO amateur_event_pages VALUES (?, ?, ?)',
                             card_page_rows(sport, json.loads(events)))


def card_page_rows(sport, events):
    return [(card['slug'] if 'slug' in card else card_slug(sport, card['url']),
             card.get('category', sport), json.dumps(card)) for card in events]


def cached_amateur_events(db_file):
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        return {sport: json.loads(events) for sport, events in conn.execute(
            'SELECT sport, events_json FROM amateur_event_cache')}


def saved_past_events(db_file, state, today, listings):
    """Recover public event pages that have aged out of the rolling calendar."""
    cards = {card['slug']: (sport, card) for sport, card in listings}
    # California's starter and editorial cards can predate the first calendar import.
    if state == 'ca':
        for slug, saved in STARTER_CARDS.items():
            cards.setdefault(slug, saved)
        for slug, event in COVERAGE.items():
            if event.get('state', 'ca') == state and not event.get('calendar_pilot'):
                sport = event.get('category') or event['sport'].casefold().removeprefix('amateur ')
                cards.setdefault(slug, (sport, dict(event, name=event['title'])))
    # Load the saved rows together. A reschedule or withdrawal must also override
    # the original listing, even when the new date or state falls outside this view.
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        for slug, sport, raw in conn.execute('''SELECT slug, sport, event_json FROM amateur_event_pages
                WHERE json_valid(event_json) AND (
                    (coalesce(json_extract(event_json,'$.state'),'ca') = ? AND json_extract(event_json,'$.date') < ?)
                    OR slug IN (SELECT value FROM json_each(?)))''', (state, today.isoformat(), json.dumps(list(cards)))):
            if not COVERAGE.get(slug, {}).get('replace_imported_card'):
                card = json.loads(raw)
                if isinstance(card, dict) and 'url' in card and 'source' in card:
                    cards[slug] = sport, card
                else:
                    cards.pop(slug, None)  # A partial record cannot render an event page.
    for slug, (sport, card) in cards.items():
        if (sport not in AMATEUR_SPORTS or slug in REGIONAL_EVENT_ALIASES or card.get('state', 'ca') != state
                or not card.get('calendar_visible', True) or card.get('duplicate_of')):
            continue
        try:
            day = date.fromisoformat(str(card['date']))
            end = max(day, date.fromisoformat(str(card.get('end_date') or day)))
        except (KeyError, ValueError):
            continue
        if not card.get('name') or 'venue' not in card:
            continue
        if end < today:
            yield sport, dict(slug=slug, name=card['name'], date=day, end_date=end, venue=card['venue'])


def cached_amateur_event(db_file, slug):
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        row = conn.execute('''SELECT sport, event_json, event_date, starts_at FROM amateur_event_pages
            LEFT JOIN amateur_event_starts USING (slug) WHERE slug=?''', (slug,)).fetchone()
    if not row:
        return None
    card = json.loads(row[1])
    if row[2] and (row[2] == card['date'] or 'starts_at' not in card):
        card['starts_at'] = row[3]
    return row[0], card


def _start_on_date(value, day, state='ca'):
    if not isinstance(value, str) or not re.match(r'^\d{4}-\d\d-\d\d[T ]\d\d:\d\d', value):
        return None
    try:
        when = datetime.fromisoformat(value)
    except ValueError:
        return None
    sources = REGIONAL_SOURCES.get(state)
    zone = ZoneInfo(sources.zone) if sources else PACIFIC
    when = when.astimezone(zone) if when.tzinfo else when.replace(tzinfo=zone)
    return when.isoformat() if when.date() == day else None


def _public_promotion(card, curated, state):
    """A listing source can be a venue, registry or commission. Only use promotion names."""
    name = card.get('promotion') or curated.get('promotion')
    if isinstance(name, str) and name.strip():
        return name.strip()
    title = card['name'].strip()
    if state == 'ca' and re.match(r'^UNF\s*\d+\b', title, re.I):
        return 'Up Next Fighting'
    if state == 'ca' and re.match(r'^FXC\b', title, re.I):
        return 'FXC'
    if state == 'ca' and re.match(r'^Fight Club OC\b', title, re.I):
        return 'SOCA Fights'
    if state == 'ga' and re.match(r'^NFC\s+\d+\b', title, re.I):
        return 'National Fighting Championship'
    if state == 'ut' and re.match(r'^CFC\s+\d+\b', title, re.I):
        return 'Crown Fighting Championships'
    if state == 'wa' and re.match(r'^COGA\s+\d+\b', title, re.I):
        return 'Combat Games'
    for prefix, full in (
        ('Fierce FC', 'Fierce Fighting Championship'), ('LFA', 'Legacy Fighting Alliance'),
        ('CFFC', 'Cage Fury Fighting Championships'), ('WFC', 'World Fighting Championships'),
        ('BKFC', 'Bare Knuckle Fighting Championship'), ('Gamebred FC', 'Gamebred Fighting Championship'),
    ):
        if re.match(rf'^{re.escape(prefix)}(?:\s+\d+\b|:)', title, re.I):
            return full
    return ''


def registry_sections(slug, card):
    """Only combine divisions explicitly linked to one reviewed promoter event."""
    if (slug == FURY_128 and card['date'] == '2027-01-24' and card.get('state') == 'tx'
            and card.get('category') == 'mma' and card.get('calendar_visible', True)):
        return FURY_SECTIONS
    seed = COVERAGE.get(slug, {})
    if (not seed or seed.get('state') != card.get('state') or seed.get('category') != card.get('category')
            or seed['date'] != card['date'] or not card.get('calendar_visible', True)):
        return ()
    urls = tuple(dict.fromkeys(url for _, url in seed.get('lineup_sources', ())
                               if url.startswith('https://combatreg.com/events/')))
    if len(urls) > 1 and (card.get('url') in urls or card.get('url') == seed.get('official_url')):
        return urls
    return ()


def regional_event(db_file, slug):
    if slug in REGIONAL_EVENT_ALIASES:
        return None
    local = current_app.extensions.get('local_regional_cards') if has_app_context() else None
    shared = None
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        shared = g.nationwide_cards.get(slug) if 'nationwide_cards' in g else nationwide.card(slug)
    curated = COVERAGE.get(slug, {})
    replace_imported = curated.get('replace_imported_card')
    cached = cached_amateur_event(db_file, slug) if not shared and not replace_imported else None
    starter = STARTER_CARDS.get(slug) if not replace_imported else None
    saved = (local.saved_event(slug) if local else None)
    if not saved and not replace_imported:
        saved = shared or cached or starter
    if saved is None and curated:
        sport = curated.get('category') or curated['sport'].casefold().removeprefix('amateur ')
        if sport not in AMATEUR_SPORTS:
            return None
        saved = sport, dict(name=curated['title'], date=curated['date'], venue=curated['venue'],
                            end_date=curated.get('end_date', curated['date']), url=curated['official_url'],
                            source=curated.get('source', 'Official event listing'),
                            details=curated.get('details'))
    if saved is None:
        return None
    sport, card = saved
    if saved is shared:
        card = corrected_listing(slug, card)
    # Older scans stored the last division as the headline for the entire show.
    if saved is shared and curated and registry_sections(slug, card):
        card = dict(card, name=curated['title'], venue=curated['venue'], url=curated['official_url'],
                    source=curated['source'], sport_label=curated['sport'])
    day = date.fromisoformat(str(card['date']))
    end = max(day, date.fromisoformat(str(card.get('end_date') or card['date'])))
    sources = [card, cached[1] if cached else {}, starter[1] if starter else {}, curated]
    starts_at = next((source['starts_at'] for source in sources if 'starts_at' in source), None)
    state = card.get('state', curated.get('state', 'ca'))
    lineup_sources = list(curated.get('lineup_sources', ()))
    if slug in PROMOTER_PAGES:
        lineup_sources.append((curated['source'], curated['official_url']))
    if slug == FURY_128:
        lineup_sources.extend(zip(('Professional bout card', 'Amateur bout card'), FURY_SECTIONS))
    alternates = []
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        for alternate in ALIASES_BY_EVENT.get(slug, ()):
            entry = (g.nationwide_cards.get(alternate) if 'nationwide_cards' in g else nationwide.card(alternate))
            if entry and entry[0] == sport and entry[1].get('state') == state:
                alternates.append(entry[1])
    if slug in FIGHT_CARDS and FIGHT_CARDS[slug] not in lineup_sources:
        lineup_sources.insert(0, FIGHT_CARDS[slug])
    tickets, lineup_sources = public_links(slug, card, alternates, lineup_sources)
    return dict(
        curated, category=sport, sport=card.get('sport_label', curated.get('sport', AMATEUR_SPORTS[sport])),
        state=state,
        title=card['name'], promotion=_public_promotion(card, curated, state),
        date=day.isoformat(), date_label=day.strftime('%A, %B %d, %Y'),
        starts_at=_start_on_date(starts_at, day, state),
        end_date=end.isoformat(), end_date_label=end.strftime('%B %d, %Y'),
        venue=card['venue'], official_url=card['url'],
        ticket_url=tickets[0] if tickets else None, ticket_urls=tickets, lineup_sources=lineup_sources,
        source=card['source'], details=card.get('details'),
        calendar_visible=card.get('calendar_visible', True) and not card.get('duplicate_of'),
        articles=public_articles(slug), promoter_bouts=supplemental_bouts(curated),
    )


def cached_amateur_lineup(db_file, slug):
    local = current_app.extensions.get('local_regional_cards') if has_app_context() else None
    if local:
        override = local.lineup(slug)
        if override is not None:
            return override
    if COVERAGE.get(slug, {}).get('replace_imported_card'):
        return None
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        lineup = g.nationwide_lineups.get(slug) if 'nationwide_lineups' in g else nationwide.lineup(slug)
        if lineup is not None:
            return lineup
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        row = conn.execute('SELECT bouts_json FROM amateur_bout_lineups WHERE slug=?', (slug,)).fetchone()
    return json.loads(row[0]) if row else None


def lineup_info(slug, has_bouts, checks):
    """Keep an unsuccessful attempt distinct from the last successful lineup read."""
    check = checks.get(slug, {}) if isinstance(checks, dict) else {}
    curated = COVERAGE.get(slug, {})
    checked = check.get('checked')
    if not checked and has_bouts and curated.get('bouts'):
        checked = curated.get('lineup_checked_on')
    if has_bouts:
        label = 'Bouts verified' if check.get('status') == 'verified' or checked else 'Bouts listed'
        if check.get('status') in ('failed', 'awaiting'):
            label = 'Previously listed bouts'
    else:
        label = 'Lineup pending' if not check.get('failed') else 'Lineup unavailable'
    return dict(label=label, checked=checked, failed=check.get('failed'))


def calendar_bout_counts(db_file, slugs):
    """Count the rows the event page will show, honoring local and source lineup overrides."""
    counts = {slug: len(COVERAGE.get(slug, {}).get('bouts', ())) for slug in slugs}
    imported_slugs = [slug for slug in slugs if not COVERAGE.get(slug, {}).get('replace_imported_card')]
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        counts.update(conn.execute('''SELECT slug, json_array_length(bouts_json) FROM amateur_bout_lineups
            WHERE slug IN (SELECT value FROM json_each(?))''', (json.dumps(imported_slugs),)))
    local = current_app.extensions.get('local_regional_cards') if has_app_context() else None
    if local:
        counts.update(local.lineup_counts(slugs))
    if has_app_context() and 'nationwide_lineups' in g:
        counts.update((slug, len(g.nationwide_lineups[slug])) for slug in imported_slugs if slug in g.nationwide_lineups)
    return counts


def confirmed_bouts(lineup):
    return [(bout['red'], bout['blue'], None, None) for bout in lineup
            if not bout.get('research_hold') and bout.get('red') and bout.get('blue') and bout['red'] != bout['blue']]


def research_bouts(event, lineup):
    if has_final_lineup(event):
        lineup = event['archived_lineup']
    current = list(event.get('bouts', ())) if lineup is None else confirmed_bouts(lineup)
    return current + confirmed_bouts(research_promoter_bouts(event, (row[:2] for row in current)))


def brief_submission_cards(db_file, *, include_unconfirmed=False):
    """Research requires named matchups. A promoter can speak for any Regional card."""
    cards = {}
    for slug, event in COVERAGE.items():
        bouts = research_bouts(event, None)
        if bouts or include_unconfirmed:
            cards[slug] = dict(title=event['title'], date=str(event['date']), sport=event['sport'], bouts=bouts)
    if include_unconfirmed:
        for slug, (sport, card) in STARTER_CARDS.items():
            cards.setdefault(slug, dict(title=card['name'], date=str(card['date']),
                                        sport=AMATEUR_SPORTS[sport], bouts=[]))
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        rows = conn.execute('''SELECT pages.slug, sport, event_json, bouts_json
            FROM amateur_event_pages AS pages
            LEFT JOIN amateur_bout_lineups AS lineups ON pages.slug = lineups.slug''').fetchall()
    for slug, sport, raw_event, raw_lineup in rows:
        event = json.loads(raw_event)
        lineup = json.loads(raw_lineup) if raw_lineup is not None else None
        bouts = research_bouts(COVERAGE.get(slug, {}), lineup)
        if bouts or include_unconfirmed:
            cards[slug] = dict(title=event['name'], date=event['date'],
                               sport=event.get('sport_label', AMATEUR_SPORTS[sport]), bouts=bouts)
        else:
            cards.pop(slug, None)
    if has_app_context() and (nationwide := current_app.extensions.get('nationwide')):
        lineups = g.nationwide_lineups if 'nationwide_lineups' in g else nationwide.lineups()
        saved_cards = g.nationwide_cards if 'nationwide_cards' in g else nationwide.cards()
        for slug, (sport, card) in saved_cards.items():
            curated = COVERAGE.get(slug, {})
            lineup = lineups.get(slug)
            if has_final_lineup(curated):
                bouts = research_bouts(curated, lineup)
            elif lineup is not None or include_unconfirmed:
                bouts = confirmed_bouts(lineup or [])
            else:
                continue
            cards[slug] = dict(title=card['name'], date=card['date'],
                               sport=card.get('sport_label', AMATEUR_SPORTS[sport]), bouts=bouts)
    return dict(sorted(((slug, card) for slug, card in cards.items() if slug not in REGIONAL_EVENT_ALIASES),
                       key=lambda row: (row[1]['date'], row[1]['title']), reverse=True))


def fetch_camo_lineup(event, *, metadata=None):
    url = event['url']
    slug = card_slug('mma', url)
    schedule = None
    try:
        soup = BeautifulSoup(fetch_html(url), 'html.parser')
        schedule = _camo_start(soup)
        rows = _camo_bouts(soup)
        if metadata is not None and (title := soup.select_one('h1')):
            links = soup.select('link[rel="canonical"][href]')
            metadata.update(
                title=title.get_text(' ', strip=True),
                canonical=links[0]['href'] if len(links) == 1 else None,
                badges={badge.get_text(strip=True).casefold()
                        for badge in title.parent.select('[data-slot="badge"]')},
                has_results=any(re.fullmatch(r'Winner|Draw|No Contest|R\d+ · \d+:\d\d',
                                             node.get_text(' ', strip=True), re.I)
                                for node in soup.select('[data-slot="card"] p, [data-slot="card"] span')))
        return slug, rows, schedule
    except (OSError, ValueError) as exc:
        log.warning('CAMO lineup refresh failed for %s (%s). Kept previous lineup.', slug, type(exc).__name__)
        return slug, None, schedule


def refresh_amateur_lineups(db_file):
    mma_cards = cached_amateur_events(db_file).get('mma', [])
    with ThreadPoolExecutor(max_workers=3) as workers:
        results = list(workers.map(fetch_camo_lineup, mma_cards))
    with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
        conn.executemany('''INSERT INTO amateur_bout_lineups(slug, bouts_json) VALUES(?, ?)
            ON CONFLICT(slug) DO UPDATE SET bouts_json=excluded.bouts_json''',
            ((slug, json.dumps(bouts)) for slug, bouts, _ in results if bouts is not None))
        conn.executemany('''INSERT INTO amateur_event_starts(slug, event_date, starts_at) VALUES(?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET event_date=excluded.event_date, starts_at=excluded.starts_at''',
            ((slug, *start) for slug, _, start in results if start is not None))
    log.info('Refreshed %d CAMO cards with published matchups', sum(bool(bouts) for _, bouts, _ in results))


def refresh_amateur_events(db_file):
    init_amateur_events(db_file)
    today = datetime.now(PACIFIC).date()
    counts = {}
    for sport, fetch_calendar in (
        ('mma', fetch_camo_calendar),
        ('boxing', lambda: parse_usa_boxing(fetch_html(BOXING_URL))),
    ):
        try:
            events = {card_slug(sport, event['url']): event for event in fetch_calendar()}
            with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                previous = conn.execute('SELECT events_json FROM amateur_event_cache WHERE sport=?',
                                        (sport,)).fetchone()
                for event in json.loads(previous[0]) if previous else ():
                    ended = date.fromisoformat(event.get('end_date', event['date']))
                    if today - timedelta(days=RECENT_PAST_DAYS) <= ended < today:
                        events.setdefault(card_slug(sport, event['url']), event)
                conn.executemany('''INSERT INTO amateur_event_pages(slug, sport, event_json) VALUES(?, ?, ?)
                    ON CONFLICT(slug) DO UPDATE SET event_json=excluded.event_json''',
                    card_page_rows(sport, events.values()))
                conn.execute('''INSERT INTO amateur_event_cache(sport, events_json) VALUES(?, ?)
                    ON CONFLICT(sport) DO UPDATE SET events_json=excluded.events_json''',
                    (sport, json.dumps(list(events.values()))))
            counts[sport] = len(events)
            log.info('Imported %d California amateur %s listings', len(events), sport)
        except (OSError, ValueError) as exc:
            counts[sport] = None
            log.warning('Amateur %s calendar refresh failed (%s). Kept previous listings.',
                        sport, type(exc).__name__)
    return counts


def calendar_horizon(today):
    year, month_index = divmod(today.year * 12 + today.month - 1 + 4, 12)
    month = month_index + 1
    return date(year, month, min(today.day, monthrange(year, month)[1]))


def fetch_state_boxing(state):
    url = BOXING_URL.replace('evt_State=CA', 'evt_State=' + state.upper())
    return [dict(event, slug=card_slug('boxing', event['url']), category='boxing', state=state)
            for event in parse_usa_boxing(fetch_html(url), state=state.upper())]


def refresh_nevada_events(db_file):
    today = datetime.now(PACIFIC).date()
    first_day = today - timedelta(days=RECENT_PAST_DAYS)
    return refresh_regional_sources(db_file, zip(NEVADA_CALENDAR_KEYS, (
        lambda: fetch_state_boxing('nv'),
        lambda: parse_nsac_calendar(fetch_html(nsac_feed('professional')), 'professional', first_day),
        lambda: parse_nsac_calendar(fetch_html(nsac_feed('amateur')), 'amateur', first_day),
    )), today)


def refresh_regional_boxing(db_file):
    today = datetime.now(PACIFIC).date()
    sources = [(state + '-usab', lambda state=state: fetch_state_boxing(state))
               for state in REGIONAL_STATES if state not in {'ca', 'nv'}]
    return refresh_regional_sources(db_file, sources, today, last_day=calendar_horizon(today))


def refresh_regional_sources(db_file, sources, today, last_day=None):
    init_amateur_events(db_file)
    first_day = today - timedelta(days=RECENT_PAST_DAYS)
    counts = {}
    for key, fetch_calendar in sources:
        try:
            events = {event['slug']: event for event in fetch_calendar()
                      if last_day is None or (event['date'] <= last_day.isoformat()
                                              and event['end_date'] >= today.isoformat())}
        except (OSError, ValueError) as exc:
            log.warning('Regional calendar %s refresh failed (%s). Kept previous listings.', key, type(exc).__name__)
            counts[key] = None
            continue
        for slug, event in events.items():
            if curated := COVERAGE.get(slug):
                event.update(name=curated['title'], venue=curated['venue'], url=curated['official_url'],
                             source=curated['source'],
                             details=curated.get('details') if event.get('calendar_visible', True) else event['details'],
                             starts_at=curated.get('starts_at') or event.get('starts_at'))
        with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            previous = conn.execute('SELECT events_json FROM amateur_event_cache WHERE sport=?', (key,)).fetchone()
            for event in json.loads(previous[0]) if previous else ():
                ended = date.fromisoformat(event['end_date'])
                if key.endswith('-usab') and first_day <= ended < today:
                    events.setdefault(event['slug'], event)
            conn.executemany('''INSERT INTO amateur_event_pages VALUES(?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET event_json=excluded.event_json''',
                card_page_rows(key, events.values()))
            conn.execute('''INSERT INTO amateur_event_cache VALUES(?, ?)
                ON CONFLICT(sport) DO UPDATE SET events_json=excluded.events_json''',
                (key, json.dumps(list(events.values()))))
        counts[key] = sum(event.get('calendar_visible', True) for event in events.values())
        log.info('Imported %d Regional listings from %s', counts[key], key)
    return counts

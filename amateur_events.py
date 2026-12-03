"""Import official California amateur event listings into a local cache."""
import json
import logging
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from ufc_events import fetch_html

log = logging.getLogger(__name__)
CAMO_URL = 'https://camomma.org/events'
BOXING_URL = ('https://usaboxing.webpoint.us/wp15/Events2/Events-wp.php'
              '?evtc_CategoryGroup=Sanctioned+Event&evt_State=CA&FRM=Y&RF=ST')
PACIFIC = ZoneInfo('America/Los_Angeles')


def parse_camo(html):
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
    return list(events.values())


def parse_usa_boxing(html):
    soup = BeautifulSoup(html, 'html.parser')
    rows = soup.select('.card-body .card-title a')
    if not rows:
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
        venue = re.search(r'\(([^()]+,\s*CA)\)$', text)
        if not venue:
            continue
        days = re.match(r'^(\d{1,2}/\d{1,2}/\d{4})(?:\s*-\s*(\d{1,2}/\d{1,2}/\d{4}))?', text)
        if not days:
            raise ValueError('Invalid date on a California boxing event')
        start = datetime.strptime(days[1], '%m/%d/%Y').date()
        end = datetime.strptime(days[2], '%m/%d/%Y').date() if days[2] else start
        url = urljoin(BOXING_URL, path)
        events[url] = dict(name=anchor.get_text(' ', strip=True), date=start.isoformat(),
                           end_date=end.isoformat(), venue=venue[1], details='',
                           url=url, source='USA Boxing event listing')
    return list(events.values())


def init_amateur_events(db_file):
    with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS amateur_event_cache (
            sport TEXT PRIMARY KEY, events_json TEXT NOT NULL)''')


def cached_amateur_events(db_file):
    with closing(sqlite3.connect(db_file, timeout=30)) as conn:
        return {sport: json.loads(events) for sport, events in conn.execute(
            'SELECT sport, events_json FROM amateur_event_cache')}


def refresh_amateur_events(db_file):
    init_amateur_events(db_file)
    today = datetime.now(PACIFIC).date()
    counts = {}
    for sport, url, parse in (
        ('mma', CAMO_URL, parse_camo),
        ('boxing', BOXING_URL, parse_usa_boxing),
    ):
        try:
            events = {event['url']: event for event in parse(fetch_html(url))}
            with closing(sqlite3.connect(db_file, timeout=30)) as conn, conn:
                conn.execute('BEGIN IMMEDIATE')
                previous = conn.execute('SELECT events_json FROM amateur_event_cache WHERE sport=?',
                                        (sport,)).fetchone()
                for event in json.loads(previous[0]) if previous else ():
                    ended = date.fromisoformat(event.get('end_date', event['date']))
                    if today - timedelta(days=45) <= ended < today:
                        events.setdefault(event['url'], event)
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

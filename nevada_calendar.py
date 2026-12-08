"""Read fight dates from the Nevada Athletic Commission's public calendars."""
from datetime import datetime, timedelta
from hashlib import sha256
import re
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup


PACIFIC = ZoneInfo('America/Los_Angeles')
NSAC_CALENDARS = {
    'amateur': 'pornt7fdh0ikm0kcrjkl4ilnbo',
    'professional': 'kmvuar97kvumm2l7t9m6t4rpr0',
}


def nsac_feed(level):
    calendar = NSAC_CALENDARS[level]
    return f'https://calendar.google.com/calendar/ical/{calendar}%40group.calendar.google.com/public/basic.ics'


def calendar_time(value):
    if len(value) == 8:
        return datetime.strptime(value, '%Y%m%d').date(), None
    if value.endswith('Z'):
        timestamp = datetime.strptime(value, '%Y%m%dT%H%M%S%z').astimezone(PACIFIC)
    else:
        timestamp = datetime.strptime(value, '%Y%m%dT%H%M%S').replace(tzinfo=PACIFIC)
    return timestamp.date(), timestamp.isoformat()


def ical_text(value):
    return re.sub(r'\\([,;\\nN])', lambda match: ' ' if match[1].lower() == 'n' else match[1], value).strip()


def parse_nsac_calendar(ical, level, first_day):
    unfolded = re.sub(r'\r?\n[ \t]', '', ical).strip()
    if not unfolded.startswith('BEGIN:VCALENDAR') or not unfolded.endswith('END:VCALENDAR'):
        raise ValueError('Incomplete Nevada commission calendar')
    source_url = f'https://www.boxing.nv.gov/events/{level}-calendar/'
    events = []
    for entry in re.findall(r'BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT', unfolded, re.S):
        fields = {}
        for line in entry.splitlines():
            key, separator, value = line.partition(':')
            if separator:
                fields[key.split(';', 1)[0]] = value
        summary = ical_text(fields.get('SUMMARY', ''))
        match = re.search(r'\b(MMA|BOXING)\s+EVENT\b', summary, re.I)
        venue = ical_text(fields.get('LOCATION', ''))
        if not match or not re.search(r'\b(?:NV|Nevada)\b', venue, re.I):
            continue
        start, starts_at = calendar_time(fields['DTSTART']) if fields.get('DTSTART') else (None, None)
        if start is None or start < first_day:
            continue
        sport = match[1].lower()
        description = BeautifulSoup(ical_text(fields.get('DESCRIPTION', '')), 'html.parser').get_text(' ', strip=True)
        promoter = re.split(r'\s+will\s+promote\b', description, maxsplit=1, flags=re.I)
        organizer = promoter[0].strip() if len(promoter) == 2 else ''
        if re.search(r'\b(?:UFC|Ultimate Fighting Championship|Zuffa)\b', organizer, re.I):
            continue
        uid = fields.get('UID')
        if not uid:
            raise ValueError('Nevada commission event is missing its calendar ID')
        label = 'Pro-am' if 'PRO/AM' in summary.upper() else ('Pro' if level == 'professional' else 'Amateur')
        label += ' MMA' if sport == 'mma' else ' Boxing'
        end_value = fields.get('DTEND', '')
        end = calendar_time(end_value)[0] if end_value else start
        if len(end_value) == 8:
            end -= timedelta(days=1)  # All-day calendar end dates are exclusive.
        slug = 'nv-' + sport + '-' + sha256(uid.encode()).hexdigest()[:20]
        if sport == 'mma' and start.isoformat() == '2026-12-18' and organizer == 'Legacy Fighting Alliance':
            slug = 'nv-lfa-248'
        cancelled = fields.get('STATUS') == 'CANCELLED' or bool(re.search(r'\bcancel+ed\b', summary, re.I))
        sport_name = 'MMA' if sport == 'mma' else 'boxing'
        name = f'{label} event'
        if organizer:
            name = organizer if sport_name.casefold() in organizer.casefold() else f'{organizer} {sport_name}'
        events.append(dict(slug=slug, category=sport, state='nv', sport_label=label,
                           name=name,
                           date=start.isoformat(), end_date=max(start, end).isoformat(), starts_at=starts_at,
                           venue=venue, url=source_url, source='Nevada Athletic Commission calendar',
                           details='Cancelled' if cancelled else label, calendar_visible=not cancelled))
    return events

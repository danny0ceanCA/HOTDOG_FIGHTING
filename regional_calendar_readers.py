"""Read primary calendars whose event records aren't published as JSON-LD."""
from datetime import datetime
from hashlib import sha256
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from mma_gap_sources import day_from_text


SOCA_SCHEDULE = 'https://socafights.com/upcoming-events/'
FURY_SCHEDULE = 'https://www.furyfc.tv/events'
NJ_SCHEDULE = 'https://www.njoag.gov/about/divisions-and-offices/state-athletic-control-board-home/event-schedule/'
UNCONFIRMED = re.compile(r'\b(?:cancell?ed|postponed|tentative|tba|tbd|results?)\b', re.I)

# These are directory, licensing, results, agenda or download pages, or landing
# pages for calendars already read from their native feed. Keep the links for
# research without asking the event parser to interpret them as fight cards.
REFERENCE_PAGES = {
    'California State Athletic Commission events', 'CAMO amateur MMA calendar and cards',
    'Nevada Athletic Commission event calendars', 'Oregon State Athletic Commission results',
    'Oregon State Athletic Commission promoters', 'Washington amateur MMA sanctioners',
    'Pete Suazo Utah Athletic Commission', 'Arizona Boxing and MMA Commission agendas',
    'Florida Athletic Commission and amateur sanctioner guidance',
    'Georgia Athletic and Entertainment Commission', 'Georgia commission agendas',
}


def soca_cards(fetch, start, end):
    calendar = BeautifulSoup(fetch(SOCA_SCHEDULE), 'html.parser')
    entries = {}
    for row in calendar.select('a.upcoming-event-card[href]'):
        name = row.select_one('.upcoming-event-card-title')
        when = row.select_one('.upcoming-event-card-date')
        if not name or not when or name.get_text(strip=True).casefold() != 'fight club oc':
            continue
        day = day_from_text(when.get_text(' ', strip=True))
        url = urljoin(SOCA_SCHEDULE, row['href'])
        if day and re.fullmatch(r'https://socafights\.com/events/fight-club-oc-[\w-]+/?', url):
            entries[url] = day
    if not entries:
        raise ValueError('Missing Fight Club OC event listings')
    for url, day in entries.items():
        if not start <= day <= end:
            continue
        page = BeautifulSoup(fetch(url), 'html.parser')
        fields = {}
        for label in page.select('.event-info-label'):
            value = label.find_next_sibling(class_='event-info-value')
            if value:
                fields[label.get_text(strip=True)] = value.get_text(' ', strip=True)
        city, venue = fields.get('City', ''), fields.get('Venue', '')
        title = page.find('h1')
        if (not title or title.get_text(' ', strip=True).casefold() != 'fight club oc'
                or day_from_text(fields.get('Fight Night', '')) != day or not venue
                or not city.endswith(', CA') or 'BOXING & MMA' not in page.get_text(' ', strip=True).upper()):
            raise ValueError('Unverified Fight Club OC event details')
        if UNCONFIRMED.search(' '.join(fields.values())) or re.search(
                r'\b(?:cancell?ed|postponed)\b', page.get_text(' ', strip=True), re.I):
            continue
        yield dict(slug='ca-fight-club-oc-' + day, state='ca', name='Fight Club OC',
                   category='mma', sport_label='MMA & Boxing', date=day, end_date=day,
                   venue=f'{venue}, {city}', url=url, source='Fight Club OC')


def fury_cards(html):
    found = False
    for section in BeautifulSoup(html, 'html.parser').select('section.wixui-column-strip'):
        lines = [line.strip() for line in section.stripped_strings if line.strip('\u200b ')]
        if len(lines) < 4 or not re.fullmatch(r'FURY (?:FC|AMATEUR SERIES) \d+', lines[0], re.I):
            continue
        if UNCONFIRMED.search(' '.join(lines)):
            continue
        day = day_from_text(lines[1])
        location = next((i for i, line in enumerate(lines) if re.search(r',\s*TX\s+\d{5}\b', line)), None)
        if not day or not location or location < 3:
            continue
        found = True
        name = lines[0].title().replace(' Fc ', ' FC ')
        venue = ', '.join(lines[location-1:location+1])
        yield dict(slug='tx-' + name.lower().replace(' ', '-'), state='tx', name=name,
                   category='mma', sport_label='Amateur MMA' if 'Amateur' in name else 'MMA',
                   date=day, end_date=day, venue=venue, url=FURY_SCHEDULE, source='Fury FC')
    if not found:
        raise ValueError('Missing dated Fury FC events')


def new_jersey_cards(html):
    found = False
    for row in BeautifulSoup(html, 'html.parser').select('p'):
        # Entries use date, sport, promoter, optional contact, venue and city.
        for br in row.select('br'):
            br.replace_with('\n')
        parts = [part.strip() for part in row.get_text().splitlines() if part.strip()]
        if len(parts) not in (5, 6) or not re.fullmatch(r'\d{2}\.\d{2}\.\d{2}', parts[0]):
            continue
        if UNCONFIRMED.search(' '.join(parts)):
            continue
        sport = re.fullmatch(r'\(\s*(?:pro/am|pro|amateur)?\s*(mma|boxing)\s*\)', parts[1], re.I)
        if not sport:
            continue
        try:
            day = datetime.strptime(parts[0], '%m.%d.%y').date().isoformat()
        except ValueError:
            continue
        found = True
        category = sport[1].lower()
        venue = f'{parts[-2]}, {parts[-1]}, NJ'
        name = parts[2]
        key = sha256(f'{day}:{category}:{name}:{venue}'.encode()).hexdigest()[:18]
        yield dict(slug='nj-commission-' + key, state='nj', name=name, category=category,
                   sport_label='MMA' if category == 'mma' else 'Boxing', date=day, end_date=day,
                   venue=venue, url=NJ_SCHEDULE, source='New Jersey State Athletic Control Board',
                   listing_only=True)
    if not found:
        raise ValueError('Missing dated New Jersey commission events')


def already_listed(card, known):
    """Prefer the existing event URL and lineup when calendar names use aliases."""
    def series(title):
        title = ' '.join(re.findall(r'\w+', title.casefold()))
        if re.match(r'^(?:fxc\b|west coast fighting\b)', title):
            return 'fxc'
        if re.match(r'^(?:cffc\b|cage fury fighting championships?\b)', title):
            return 'cffc'
        fury = re.match(r'^fury (?:fc|fighting championships?) (\d+)\b', title)
        if fury:
            return f'fury fc {fury[1]}'
        return title

    for sport, existing in known.values():
        if (sport != card['category'] or existing['state'] != card['state']
                or existing['date'] != card['date'] or existing['url'] == card['url']):
            continue
        if series(existing['name']) == series(card['name']):
            return True
    return False

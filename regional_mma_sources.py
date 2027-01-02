"""Verified organizer formats from the nationwide MMA source research."""
from datetime import datetime
from hashlib import sha256
import json
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from nationwide_store import STATES


RDC_URL = 'https://realdealchampionship.com/'
LSAC_FEED = 'https://lsacomm.com/wp-json/wp/v2/new-result/591'
FIGHTERTIX_HOST = 'www.fightertix.com'
FIGHTERTIX_URL = 'https://' + FIGHTERTIX_HOST + '/'
COMMISSION_TABLES = (
    ('in', 'Indiana Gaming Commission', 'https://www.in.gov/igc/athletic-division/athletic-events',
     ('Event Date', 'Promoter', 'City', 'Location', 'Combat Sport'), '%Y-%m-%d'),
    ('la', 'Louisiana State Athletic Commission', 'https://lsacomm.com/new-result/events-list/',
     ('Date', 'Event Name', 'Location', 'Year', 'Event Type'), '%B %d, %Y'),
    ('mn', 'Minnesota Office of Combative Sports', 'https://www.dli.mn.gov/our-areas-service/combative-sports/calendar-combative-sports-events',
     ('Date', 'Name', 'Time', 'Location'), '%b %d %Y'),
    ('wi', 'Wisconsin DSPS', 'https://dsps.wi.gov/a-z-professions-list/unarmed-combat-sports/event-calendars/unarmed-combat-{year}-event-calendar/',
     ('Date', 'Promotion/Promoter', 'Type of Event', 'Location'), '%m/%d/%Y'),
)
MMA_STRUCTURED_SOURCES = (
    (None, 'Legacy Fighting Alliance', 'https://www.lfa.com/events/', r'LFA\s+\d+\b'),
    (None, 'World Fighting Championships', 'https://www.wfcfights.com/events', ''),
    ('ky', 'ONI Fights on SimpleTix', 'https://www.simpletix.com/e/onifights-6-legacy-tickets-303400', ''),
    ('co', 'Battle MMA on ThunderTix', 'https://battlemmachampionships.thundertix.com/events/274442?only_one=true', ''),
)
MMA_DETAIL_INDEXES = (
    (None, 'Fierce Fighting Championship', 'https://www.fiercefightingchampionship.com/event-calendar',
     r'/event-calendar/\d{1,4}/\d{1,2}/[^/]+(?:/[^/]+)?', r'(?:FFC|Fierce FC)\s+\d+\b'),
    ('wa', 'Combat Games', 'https://www.coga.tv/events', r'/events/coga-[\w-]+', r'COGA\s+\d+\b'),
    ('ut', 'Crown Fighting Championships', 'https://www.crownfc.net/events', r'/events/cfc-\d+', r'CFC\s+\d+\b'),
    ('ca', 'FXC', 'https://www.eventbrite.com/o/33425863563',
     r'/e/(?:fxc-presents-)?west-coast-fighting-[\w-]+-tickets-\d+', r'(?:FXC Presents )?West Coast Fighting\b'),
)
FIGHTERTIX_PATH = re.compile(r'/event/[^/]+-(\d+)')
NO_UPCOMING = re.compile(r'No upcoming events(?: scheduled| found)?\.?', re.I)


def event_detail_urls(url, path_pattern, html):
    origin = urlsplit(url).netloc
    soup = BeautifulSoup(html, 'html.parser')
    seen = set()
    for link in soup.select('a[href]'):
        parts = urlsplit(urljoin(url, link['href']))
        if parts.scheme != 'https' or parts.netloc != origin or not re.fullmatch(path_pattern, parts.path):
            continue
        if parts.path not in seen:
            seen.add(parts.path)
            yield f'https://{origin}{parts.path}'


def fightertix_lineup(html):
    soup = BeautifulSoup(html, 'html.parser')
    card = soup.select_one('.ft-fightcard')
    if card is None:
        return None
    bouts = []
    for fight in card.select('.fc-fight'):
        names = [name.get_text(' ', strip=True) for name in fight.select('.fc-row .fc-fighter .fc-name a')]
        if len(names) != 2 or not all(names) or names[0] == names[1]:
            continue
        style = fight.find(string=lambda value: value and value.strip().upper() == 'MMA')
        if style:
            weight = re.search(r'\b\d+\s*lbs?\b', fight.get_text(' ', strip=True), re.I)
            details = f'MMA · {weight[0]}' if weight else 'MMA'
            if fight.find(string=lambda value: value and 'Title Fight' in value):
                details += ' · Title fight'
            bouts.append((*names, details))
    return bouts


def fightertix_cards(fetch):
    index = BeautifulSoup(fetch(FIGHTERTIX_URL), 'html.parser')
    links = [urljoin(FIGHTERTIX_URL, a['href']) for a in index.select('table a[href]')]
    seen = set()
    readable = False
    for link in links:
        parts = urlsplit(link)
        event = FIGHTERTIX_PATH.fullmatch(parts.path)
        if parts.scheme != 'https' or parts.netloc != FIGHTERTIX_HOST or not event or event[1] in seen:
            continue
        seen.add(event[1])
        detail_url = f'https://{FIGHTERTIX_HOST}{parts.path}'
        html = fetch(detail_url)
        soup = BeautifulSoup(html, 'html.parser')
        heading = soup.find('h1')
        fields = {}
        for row in soup.select('tr'):
            cells = row.find_all(['th', 'td'], recursive=False)
            if len(cells) == 2:
                fields[cells[0].get_text(' ', strip=True)] = cells[1].get_text(' ', strip=True)
        if not heading or not {'Date', 'Location', 'Venue'} <= fields.keys():
            continue
        readable = True
        state = next((code for code, name in STATES.items() if re.search(
            rf',\s*(?:{re.escape(name)}|{code})\s+\d{{5}}\b', fields['Location'], re.I)), None)
        if not state:
            continue
        if not fightertix_lineup(html):
            continue
        day = datetime.strptime(fields['Date'], '%B %d, %Y').date().isoformat()
        yield dict(slug='fightertix-' + event[1], state=state, category='mma', sport_label='MMA',
                   name=heading.get_text(' ', strip=True), date=day, end_date=day, venue=fields['Venue'],
                   url=detail_url, source='FighterTix', ticket_url=detail_url, lineup_adapter='fightertix')
    if not readable:
        raise ValueError('No readable FighterTix event pages')


def louisiana_calendar(payload, url):
    """Use only the published API representation of the same commission page."""
    entry = json.loads(payload)
    if entry['id'] != 591 or entry['link'] != url or entry['status'] != 'publish':
        raise ValueError('Unexpected Louisiana calendar')
    html = entry['content']['rendered']
    if not isinstance(html, str) or not html.strip():
        raise ValueError('Missing Louisiana calendar')
    return html


def commission_cards(state, label, url, columns, date_format, html):
    found = False
    soup = BeautifulSoup(html, 'html.parser')
    if state == 'la' and any(NO_UPCOMING.fullmatch(p.get_text(' ', strip=True))
                             for p in soup.select('.events-container > p')):
        found = True
    for table in soup.select('table'):
        heading = table.find('tr')
        if not heading:
            continue
        fields = tuple(' '.join(cell.get_text(' ', strip=True).split()) for cell in heading.find_all(['td', 'th']))
        preceding = table.find_previous(['h2', 'h3']) if state in ('mn', 'la') else None
        if state == 'la':
            # The archive on the same page uses nearly identical columns.
            section = preceding.get_text(' ', strip=True).casefold() if preceding else ''
            has_results = section == 'upcoming events' and fields == columns + ('Results',)
            if 'past events' in section or (fields != columns and not has_results):
                continue
        elif fields != columns:
            continue
        if state != 'la':
            found = True
        year = re.search(r'\b20\d{2}\b', preceding.get_text()) if preceding else None
        for row in table.select('tr')[1:]:
            cells = [cell.get_text(' ', strip=True).replace('\u200b', '').strip()
                     for cell in row.find_all('td', recursive=False)]
            if state == 'la':
                if len(cells) == 1 and NO_UPCOMING.fullmatch(cells[0]):
                    found = True
                    continue
                if (len(cells) != len(fields) or not all(cells[:5])
                        or str(datetime.strptime(cells[0], date_format).year) != cells[3]):
                    raise ValueError('Incomplete Louisiana commission listing')
                cells = cells[:5]
                found = True
            if len(cells) != len(columns):
                continue
            raw_day, name = cells[:2]
            if state == 'mn':
                sport, separator, name = name.partition('Event:')
                if not separator or not year:
                    continue
                month, space, day_of_month = raw_day.partition(' ')
                raw_day = f'{month[:3]}{space}{day_of_month} {year[0]}'
                venue = cells[3]
            else:
                sport = cells[2] if state == 'wi' else cells[-1]
                venue = f'{cells[3]}, {cells[2]}, IN' if state == 'in' else cells[-1] if state == 'wi' else cells[2]
            if not re.search(r'\bMMA\b', sport, re.I) or re.search(r'cancel+ed|postponed|tentative', ' '.join(cells), re.I):
                continue
            name = name.strip()
            if not name or not venue:
                continue
            try:
                day = datetime.strptime(raw_day, date_format).date().isoformat()
            except ValueError:
                continue
            slug = sha256(f'{state}:{day}:{name}:{venue}'.encode()).hexdigest()[:18]
            yield dict(slug=f'{state}-commission-{slug}', state=state, category='mma', sport_label='MMA',
                       name=name, date=day, end_date=day, venue=venue, url=url, source=label, listing_only=True)
    if not found:
        raise ValueError('No readable commission schedule')


def rdc_cards(html):
    soup = BeautifulSoup(html, 'html.parser')
    matches = soup.select('.rich-text__blocks .rich-text__text')
    for block in matches:
        if re.search(r'\b(?:cancelled|canceled|postponed|tentative|TBA|TBD)\b', block.parent.get_text(' ', strip=True), re.I):
            continue
        entry = re.fullmatch(r'(RDC\s+\d+)\s+([A-Z][a-z]+ \d{1,2}, \d{4})\s+.+?, AR\s+(.+)',
                             block.get_text(' ', strip=True))
        if entry:
            name, announced, venue = entry.groups()
        else:
            heading = block.parent.select_one('.rich-text__heading')
            name_match = re.match(r'RDC\s+\d+\b', heading.get_text(' ', strip=True)) if heading else None
            lines = list(block.stripped_strings)
            if not name_match or len(lines) < 2 or not re.search(r',\s*AR\s+\d{5}\b', lines[1]):
                continue
            details = re.fullmatch(r'([A-Z][a-z]+ \d{1,2}, \d{4})\s*\|\s*(.+)', lines[0])
            if not details:
                continue
            name = name_match[0]
            announced, venue = details.groups()
        day = datetime.strptime(announced, '%B %d, %Y').date().isoformat()
        anchor = block.parent.find('a', href=True)
        ticket = urlsplit(urljoin(RDC_URL, anchor['href']) if anchor else '')
        yield dict(slug='ar-rdc-' + name.split()[-1], state='ar', category='mma', sport_label='MMA',
                   name=name, date=day, end_date=day, venue=venue, url=RDC_URL,
                   source='Real Deal Championship',
                   ticket_url=ticket.geturl() if ticket.scheme == 'https' and ticket.netloc in
                   ('eventbrite.com', 'www.eventbrite.com', 'realdealchampionship.com') else '')
        return
    raise ValueError('No readable Real Deal Championship event announcement')

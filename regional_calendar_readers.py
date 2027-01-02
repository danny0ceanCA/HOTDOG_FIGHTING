"""Read primary calendars whose event records aren't published as JSON-LD."""
from datetime import datetime
from hashlib import sha256
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from mma_gap_sources import MMA, as_card, day_from_text, text


SOCA_SCHEDULE = 'https://socafights.com/upcoming-events/'
FURY_SCHEDULE = 'https://www.furyfc.tv/events'
NJ_SCHEDULE = 'https://www.njoag.gov/about/divisions-and-offices/state-athletic-control-board-home/event-schedule/'
NE_SCHEDULE = 'https://athcomm.nebraska.gov/events/upcoming-events'
DYNASTY_SCHEDULE = 'https://dynasty.mmafutures.com/'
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


def nebraska_cards(html):
    tiles = BeautifulSoup(html, 'html.parser').select('main .event-tile-contain')
    if not tiles:
        raise ValueError('Missing Nebraska commission calendar')
    for tile in tiles:
        if UNCONFIRMED.search(tile.get_text(' ', strip=True)):
            continue
        sport = text(tile, '.event-type')
        category = 'mma' if MMA.search(sport) else 'boxing' if re.search(r'\bboxing\b', sport, re.I) else None
        name = text(tile, '.event-title')
        venue = text(tile, '.building')
        city = text(tile, '.city')
        link = tile.select_one('.event-link a[href]')
        if not category or not name or not venue or not re.search(r', NE \d{5}$', city) or not link:
            continue
        target = urljoin(NE_SCHEDULE, link['href'])
        if not re.fullmatch(r'https://athcomm\.nebraska\.gov/(?:events/)?[\w-]+', target):
            continue
        day = datetime.strptime(text(tile, '.date'), '%m/%d/%y').date().isoformat()
        card = dict(slug='ne-commission-' + urlsplit(target).path.rsplit('/', 1)[-1],
                    name=name, date=day, end_date=day, state='ne', venue=f'{venue}, {city}',
                    category=category, sport_label=sport, url=target, source='Nebraska Athletic Commission',
                    listing_only=True)
        if category == 'mma' and name == 'Dynasty Combat Sports':
            card.update(lineup_sources=[('Dynasty Combat Sports', DYNASTY_SCHEDULE)],
                        lineup_adapter='dynasty', listing_only=False)
        yield card


def dynasty_lineup(card, html):
    """A rotating promoter page also contains results and archived videos."""
    soup = BeautifulSoup(html, 'html.parser')
    section = soup.select_one('section#card')
    hero = soup.select_one('.pk-hero')
    if not section or not hero:
        return None
    event = hero.get_text(' ', strip=True)
    venue = re.sub(r' \d{5}$', '', card['venue'])
    if (not text(hero, 'h1').startswith('Dynasty Combat Sports ') or venue.replace(', ', ' · ', 1) not in event
            or day_from_text(event) != card['date'] or day_from_text(text(section, '.pk-eyebrow')) != card['date']
            or text(section, 'h2') != 'Fight card' or UNCONFIRMED.search(event)):
        return None
    bouts = []
    for row in section.select('.dcs-bout-row'):
        names = [node.get_text(' ', strip=True) for node in row.select('.dcs-bout-row__corner .dcs-bout-row__name')]
        if (len(names) != 2 or names[0].casefold() == names[1].casefold()
                or text(row, '.dcs-bout-row__vs').casefold() != 'vs'
                or any(len(name.split()) < 2 for name in names)
                or UNCONFIRMED.search(row.get_text(' ', strip=True))):
            continue
        weight = text(row, '.dcs-bout-row__wc')
        details = f'MMA · {weight}' if re.fullmatch(r'\d{2,3} lbs', weight) else 'MMA'
        bouts.append((*names, details))
    return bouts or None


def asap_cards(state, label, url, html):
    section = BeautifulSoup(html, 'html.parser').select_one('#section-next-event-details')
    if not section:
        raise ValueError('Missing ASAP event logistics')
    headings = [node.get_text(' ', strip=True) for node in section.select('h3')]
    when = next((value for value in headings if day_from_text(value)), '')
    venue = next((value for value in headings if value.endswith(', RI')), '')
    if not when or not venue:
        raise ValueError('Missing ASAP date or venue')
    # ASAP runs multiple disciplines. A general fight-night announcement is insufficient.
    description = section.get_text(' ', strip=True)
    if not MMA.search(description):
        raise ValueError('Unconfirmed event sport')
    if not UNCONFIRMED.search(description):
        card = as_card(state, label, url, 'ASAP Fight Night', when, venue)
        if card:
            yield card


def already_listed(card, known):
    """Prefer the existing event URL and lineup when calendar names use aliases."""
    def series(title):
        title = ' '.join(re.findall(r'\w+', title.casefold()))
        if re.match(r'^(?:fxc\b|west coast fighting\b)', title):
            return 'fxc'
        if re.match(r'^(?:cffc\b|cage fury fighting championships?\b)', title):
            return 'cffc'
        peak = re.match(r'^(?:pfc|peak fighting championship) (\d+)\b', title)
        if peak:
            return f'peak {peak[1]}'
        if card['state'] == 'tx' and re.match(r'^(?:texas fight (?:corp|league)\b|tfl \d+\b)', title):
            return 'texas fight league'
        fury = re.match(r'^fury (?:fc|fighting championships?) (\d+)\b', title)
        if fury:
            return f'fury fc {fury[1]}'
        return title

    for slug, (sport, existing) in known.items():
        if (sport != card['category'] or existing['state'] != card['state']
                or existing['date'] != card['date'] or slug == card.get('slug')):
            continue
        if series(existing['name']) == series(card['name']):
            return True
        # Made Men omits the edition on its ticket page. Sherdog adds it.
        if (sport == 'mma' and card['state'] == 'oh'
                and {existing.get('source'), card.get('source')} == {'Made Men Promotions', 'Sherdog'}
                and all('youngstown' in entry.get('venue', '').casefold() for entry in (existing, card))):
            plain = 'live mma at penguin city'
            a, b = sorted((series(existing['name']), series(card['name'])))
            if a == plain and re.fullmatch(plain + r' \d+', b):
                return True
    return False

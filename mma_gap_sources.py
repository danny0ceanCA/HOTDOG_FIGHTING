"""Source readers for states missing from the public MMA calendar."""
from datetime import datetime
from hashlib import sha256
from html import unescape
import json
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from fight_for_it import SCHEDULE as FFI_SCHEDULE


MONTH = r'(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
DATE = rf'{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+20\d{{2}}'
MMA = re.compile(r'\bMMA\b|mixed martial arts', re.I)
REGISTRY_EVENT = re.compile(
    r'https://(?:www\.)?combatreg\.com/events/[^/?#]+:([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})', re.I)
COMMISSION_FEEDS = {
    'wy': ('WCSC', 'Wyoming'), 'wa': ('WDPA', 'Washington'),
    'oh': ('OHAC', 'Ohio'), 'az': ('ASBC', 'Arizona'),
}

# For general calendars, the existing structured reader requires a dated event, a physical
# venue, the expected state, and an explicit indication of MMA.
GAP_STRUCTURED_SOURCES = (
    ('ak', 'Solid As A Rock Fighting Championships', 'https://solidasarockfcak.com/', ''),
    ('ct', 'Reality Fighting', 'https://realityfighting.net/events/', r'Reality Fighting\b'),
    ('de', 'Delaware State Fair', 'https://www.delawarestatefair.com/events/', ''),
    ('hi', 'X-1 World Events', 'https://x1events.com/', ''),
    ('il', 'Xtreme Fighting Organization', 'https://www.xfo.world/', ''),
    ('ky', 'ONI Fights', 'https://onifights.com/', ''),
    ('me', 'New England Fights', 'https://nefights.com/', ''),
    ('md', 'The Hall fight night tickets', 'https://avenueticket.com/event/the-hall-fight-night-celebrity-showdown',
     r'The Hall Fight Night Celebrity Showdown\b'),
    ('ma', 'Cage Titans', 'https://cagetitans.com/upcoming-event', ''),
    ('mi', '313 Presents', 'https://www.313presents.com/events',
     r'MotorCity Cage Night\b'),
    ('mi', 'Visit Detroit', 'https://visitdetroit.com/sitemaps-1-event-default-1-sitemap.xml', ''),
    ('nh', 'Combat Zone MMA', 'https://www.czmma.com/', r'Combat Zone\s+\d+\b'),
    ('nm', 'APFC organizer tickets', 'https://www.eventbrite.com/e/apfc-28-new-mexico-fight-night-v-tickets-2005559149404', r'APFC\s+\d+\b'),
    ('nc', 'Fight For It', FFI_SCHEDULE, ''),
    ('ri', 'ASAP Fight League', 'https://asapfightleague.com/', ''),
    ('ri', 'CES Fights', 'https://cesfights.com/', ''),
    ('sd', 'South Dakota Athletic Commission', 'https://dlr.sd.gov/athleticcommission/', ''),
    ('tn', 'Tennessee SLUGFEST broadcast', 'https://combatsportsnow.com/event/tennessee-slugfest-15-new-year-same-violence',
     r'Tennessee SLUGFEST\s+\d+\b'),
    ('vt', 'DonnyBrooke Fight Promotions', 'https://www.joincombatconnect.com/event/bare-intentions-donnybrooke-fight-promotions-1f1u39',
     r'Bare Intentions\b'),
    ('wy', 'Wyoming Combat Sports Commission', 'https://combatreg.com/events/upcoming/commission/WCSC', ''),
)

EMPTY_SCHEDULE_SOURCES = (
    ('hi', 'X-1 World Events', 'https://x1events.com/', 'Date and venue to be announced'),
    ('me', 'Combat Sports Authority of Maine', 'https://www.mainecombatsports.com/',
     'There are no approved upcoming events at this time'),
    ('nc', 'North Carolina Boxing and Combat Sports Commission',
     'https://www.ncdps.gov/about-dps/boards-and-commissions/nc-boxing-and-combat-sports-commission/bcsc-events',
     'No upcoming events currently scheduled'),
)

SPECIAL_READERS = {
    'Solid As A Rock Fighting Championships': 'solid-rock',
    'Delaware State Fair': 'delaware',
    'Xtreme Fighting Organization': 'xfo',
    'ONI Fights': 'oni',
    'New England Fights': 'nef',
    'Cage Titans': 'cage-titans',
    '313 Presents': '313',
    'Combat Zone MMA': 'combat-zone',
    'South Dakota Athletic Commission': 'south-dakota',
    'Wyoming Combat Sports Commission': 'registry-commission',
}

HTML_SCHEDULE_SOURCES = (
    *((state, label, url, SPECIAL_READERS[label]) for state, label, url, _ in GAP_STRUCTURED_SOURCES
      if label in SPECIAL_READERS),
    ('ak', 'Alaska Fighting Championship', 'https://alaskafighting.com/', 'afc'),
    ('ks', 'Stormont Vail Events Center', 'https://www.stormontvaileventscenter.com/events/2026/ludus-fight-night-2', 'ludus'),
    ('la', 'American Kombat Alliance', 'https://www.akafights.com/schedule/', 'aka'),
    ('ma', 'Combat FC', 'https://combatfc.tv/', 'combat-fc'),
    ('nd', 'North Dakota Combative Sports Commission',
     'https://www.sos.nd.gov/business/licensing-registration/combative-sports-commission', 'north-dakota'),
    ('ok', 'Xtreme Fight Night', 'https://www.xfnfighting.com/', 'xfn'),
    ('sc', 'Ascend World Series', 'https://www.ascendworldseries.com/', 'ascend'),
    ('va', 'CageZilla', 'https://thesalisburycenter.com/cagezilla/', 'cagezilla'),
    ('wv', 'West Virginia Athletic Commission', 'https://athleticcommission.wv.gov/events', 'west-virginia'),
)


def day_from_text(value):
    match = re.search(DATE, value, re.I)
    if not match:
        return None
    month, day, year = re.sub(r'(?<=\d)(?:st|nd|rd|th)\b|[.,]', '', match[0], flags=re.I).split()
    try:
        return datetime.strptime(f'{month[:3]} {day} {year}', '%b %d %Y').date().isoformat()
    except ValueError:
        return None


def as_card(state, source, url, name, date_text, venue, ticket=''):
    day = day_from_text(date_text)
    if (not day or not name or not venue or re.search(r'\b(tentative|postponed|cancelled|canceled|tba|tbd)\b',
                                                     name + ' ' + date_text + ' ' + venue, re.I)):
        return None
    identity = sha256(f'{state}:{name.casefold()}:{day}:{url}'.encode()).hexdigest()[:18]
    return dict(slug=f'{state}-event-{identity}', state=state, category='mma', sport_label='MMA',
                name=name, date=day, end_date=day, venue=venue, source=source, url=url, ticket_url=ticket)


def text(node, selector):
    field = node.select_one(selector)
    return field.get_text(' ', strip=True) if field else ''


def link(node, selector, source):
    anchor = node.select_one(selector)
    if not anchor or not anchor.get('href'):
        return ''
    url = urljoin(source, anchor['href'])
    parts = urlsplit(url)
    return url if parts.scheme == 'https' and not parts.username and not parts.password else ''


def public_schedule_data(soup, url, fetch):
    """Read the text of the site's own public schedule bundle without executing it."""
    for script in soup.select('script[type="module"][src]'):
        path = script['src']
        if re.fullmatch(r'/assets/index-[\w-]+\.js', path):
            return fetch(urljoin(url, path))
    raise ValueError('Missing public schedule bundle')


def solid_rock_rows(soup, url, fetch):
    data = public_schedule_data(soup, url, fetch)
    title = re.search(r'Next Event: Solid As A Rock FC (\d+): ([^"•]+?)\s*•[^"•]+• Fairbanks, Alaska', data, re.I)
    if not title or not MMA.search(data):
        return
    day = re.search(rf'"SOLID AS A ROCK FC {title[1]}"[^;]{{0,250}}"{re.escape(title[2])}"'
                    rf'[^;]{{0,250}}"\w+, ({DATE})"', data, re.I)
    if not day:
        return
    # The promoter publishes the date and city. Require a matching venue listing as well.
    name = f'SAARFC {title[1]}: {title[2]}'
    full_name = f'Solid as a Rock Fighting Championship {title[1]}: {title[2]}'
    try:
        tickets = BeautifulSoup(fetch('https://tkotix.com/mma/'), 'html.parser')
    except (OSError, ValueError):
        tickets = BeautifulSoup('', 'html.parser')
    for row in tickets.select('#tko-grid-mma .tko-card'):
        if text(row, '.tko-title').casefold() != name.casefold():
            continue
        if (text(row, '.tko-loc p') != 'Fairbanks, AK'
                or day_from_text(text(row, '.tko-date')) != day_from_text(day[1])):
            raise ValueError('Conflicting Fairbanks event listings')
        venue = text(row, '.tko-loc h4')
        if venue:
            yield full_name, day[1], venue + ', Fairbanks, AK', url, ''
            return

    # The ticket index can drop a card before fight night. The Registry retains
    # the promotion's upcoming links on each edition's page.
    index = ('https://combatreg.com/events/Solid-as-a-Rock-Fighting-Championship-32-Roses-and-Rage:'
             'fd7c4405-29b0-43c2-b067-1dbb5bfdf23f')
    registry = BeautifulSoup(fetch(index), 'html.parser')
    for block in registry.select('.event--upcoming-events'):
        if text(block, 'h4') != 'Upcoming Events':
            continue
        for anchor in block.select('a.event--upcoming-event-title[href]'):
            when, _, listed = anchor.get_text(' ', strip=True).rpartition(', ')
            if listed.casefold() != full_name.casefold() or day_from_text(when) != day_from_text(day[1]):
                continue
            detail = urljoin(index, anchor['href'])
            if not REGISTRY_EVENT.fullmatch(detail):
                continue
            page = registry if detail == index else BeautifulSoup(fetch(detail), 'html.parser')
            fields = {text(tr, 'th'): text(tr, 'td') for tr in page.select('tr')}
            venue, _, city = fields.get('Location:', '').partition(' Fairbanks, Alaska')
            if (fields.get('Name:', '').casefold() == listed.casefold()
                    and day_from_text(fields.get('Date/Time:', '')) == day_from_text(day[1])
                    and venue and city.strip() == 'United States'):
                yield listed, day[1], venue + ', Fairbanks, AK', url, ''
                return


def oni_rows(soup, url, fetch):
    data = public_schedule_data(soup, url, fetch)
    for row in re.findall(r'\{id:"\d+",title:"ONI[^{}]{1,1500}status:"upcoming"\}', data):
        fields = dict(re.findall(r'(\w+):"([^"]*)"', row))
        if (MMA.search(fields.get('subtitle', '')) and fields.get('location', '').endswith(', KY')
                and fields.get('date') and fields.get('venue') and fields.get('title')):
            ticket = fields.get('ticketUrl', '')
            if not re.fullmatch(r'https://www\.simpletix\.com/e/[\w-]+', ticket):
                ticket = ''
            yield fields['title'], fields['date'], fields['venue'], url, ticket


def cage_titans_rows(soup, url, fetch):
    announcement = soup.get_text(' ', strip=True)
    if not MMA.search(announcement) or re.search(r'\b(?:cancell?ed|postponed)\b', announcement, re.I):
        return
    tickets = BeautifulSoup(fetch(urljoin(url, '/tickets-1')), 'html.parser')
    name = text(tickets, '[data-aid="ABOUT_HEADLINE_RENDERED0"]')
    lines = tickets.select('[data-aid="ABOUT_DESCRIPTION_RENDERED0"] p')
    if not name.startswith('Cage Titans') or name not in announcement or len(lines) != 3:
        return
    date_text, venue, city = (node.get_text(' ', strip=True) for node in lines)
    if not city.endswith(', MA') or not venue:
        return
    slug = re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-')
    broadcast = BeautifulSoup(fetch('https://spectationsports.com/events/' + slug), 'html.parser')
    heading = broadcast.find('h1')
    if not heading or heading.get_text(' ', strip=True) != name:
        return
    detail = heading.parent.get_text(' ', strip=True)
    when = re.search(DATE, detail, re.I)
    if (when and date_text.casefold().endswith(when[0].split(',')[0].casefold())
            and city in detail and 'upcoming' in detail.casefold()):
        yield name, when[0], venue, url, link(tickets, 'a[href^="https://www.ticketmaster.com/event/"]', url)


def new_england_rows(soup, url, fetch):
    for notice in soup.select('.jkit-postblock-content'):
        if 'presents its next event' not in text(notice, '.jkit-post-excerpt'):
            continue
        detail = link(notice, '.jkit-post-title a', url)
        if urlsplit(detail).netloc != urlsplit(url).netloc:
            continue
        article = BeautifulSoup(fetch(detail), 'html.parser')
        for block in article.select('p'):
            value = block.get_text(' ', strip=True)
            match = re.search(rf'presents its next event [“"](NEF \d+[^”"]*)[”"] on \w+, ({DATE}), '
                              r'at (?:the )?(.+?) in ([A-Za-z ]+), Maine\.', value)
            if match and MMA.search(value):
                yield match[1], match[2], f'{match[3]}, {match[4]}, ME', detail, ''
                return


def schedule_rows(soup, url, reader, fetch=None):
    if reader == 'afc':
        for row in soup.select('.elementor-widget-wrap'):
            value = row.get_text(' ', strip=True)
            ticket = link(row, 'a[href*="aftontickets.com/afc"]', url)
            match = re.fullmatch(r'/afc(\d+)/?', urlsplit(ticket).path, re.I)
            if match and urlsplit(ticket).netloc == 'aftontickets.com' and 'SULLIVAN ARENA' in value.upper():
                yield f'AFC {match[1]}', value, 'Sullivan Arena, Anchorage, AK', url, ticket
    elif reader == 'solid-rock':
        yield from solid_rock_rows(soup, url, fetch)
    elif reader == 'oni':
        yield from oni_rows(soup, url, fetch)
    elif reader == 'cage-titans':
        yield from cage_titans_rows(soup, url, fetch)
    elif reader == 'nef':
        yield from new_england_rows(soup, url, fetch)
    elif reader == 'xfo':
        for row in soup.select('#shows li'):
            name = text(row, 'strong')
            parts = re.split(r'\s+[-–—]\s+', row.get_text(' ', strip=True))
            if len(parts) == 3 and parts[0] == name and name.startswith('XFO ') and parts[2].endswith(', IL'):
                if 'Outdoor War' in name or MMA.search(name):
                    yield name, parts[1], parts[2], url, ''
    elif reader == 'aka':
        for row in soup.select('.event-item'):
            title, venue = text(row, '.event-title'), text(row, '.event-location')
            if re.fullmatch(r'AKA\s+\d+', title, re.I) and re.search(r',\s*LA\b', venue):
                detail = link(row, '.event-card-overlay', url)
                if urlsplit(detail).netloc == urlsplit(url).netloc:
                    yield title, text(row, '.event-subdate'), venue, detail, link(row, '.event-action a', url)
    elif reader == 'north-dakota':
        for heading in soup.select('h3, h4'):
            if not MMA.fullmatch(heading.get_text(' ', strip=True).split(' (')[0]):
                continue
            for block in heading.find_next_siblings():
                if block.name != 'ul':
                    break
                for row in block.select('li'):
                    venue = list(row.stripped_strings)
                    if len(venue) >= 3 and re.search(r',\s*ND\b', venue[-1]):
                        yield venue[0].removeprefix('Promoter: ').strip() + ' MMA', venue[-2], venue[-1], url, ''
    elif reader == 'west-virginia':
        for row in soup.select('.views-row'):
            name = text(row, '.views-field-title a')
            detail = link(row, '.views-field-title a', url)
            city = re.search(r'\s[-–]\s([^,]+,\s*WV)\s*$', name, re.I)
            if MMA.search(name) and city and urlsplit(detail).netloc == urlsplit(url).netloc:
                yield name[:city.start()].strip(), text(row, '.views-field-field-start-date time'), city[1], detail, ''
    elif reader == 'xfn':
        for row in soup.select('.events-list-row:not(.events-list-head)')[:8]:
            name, venue = text(row, '.el-name-link'), text(row, '.el-location')
            detail = link(row, '.el-name-link', url)
            when = text(row, '.el-date')
            if (not re.fullmatch(r'XFN\s+\d+', name) or not re.search(r',\s*OK\b', venue)
                    or urlsplit(detail).netloc != urlsplit(url).netloc):
                continue
            if name != 'XFN 415' and not MMA.search(row.get_text(' ', strip=True)):
                if not fetch:
                    continue
                try:
                    page = BeautifulSoup(fetch(detail), 'html.parser')
                except (OSError, ValueError):
                    continue
                if (text(page, '#hlEventName') != name or text(page, '#hlLocation') != venue
                        or text(page, '#hlDate') != when or re.search(
                            r'\b(?:cancell?ed|postponed)\b', page.get_text(' ', strip=True), re.I) or not any(
                            MMA.search(p.get_text(' ', strip=True)) for p in page.select('p.font_8'))):
                    continue
            yield name, when, venue, detail, link(row, 'a[data-track="get_tickets"]', url)
    elif reader == 'ludus':
        row = soup.select_one('.EventTitleModule')
        if row and text(row, 'h1') == 'Ludus Fight Night 2' and MMA.search(soup.get_text(' ', strip=True)):
            yield 'Ludus Fight Night 2', row.get_text(' ', strip=True), 'Stormont Vail Events Center, Topeka, KS', url, link(row, '.buyNowButton', url)
    elif reader == 'combat-fc':
        for row in soup.select('h2.elementor-heading-title'):
            value = row.get_text(' ', strip=True)
            if 'Combat FC MMA' in value and re.search(r'Great American Beer Hall\s+Medford\s+MA', value, re.I):
                yield 'Combat FC', value, 'Great American Beer Hall, Medford, MA', url, link(row, 'a', url)
    elif reader == 'ascend':
        for row in soup.select('.product-grid__description'):
            value = row.get_text(' ', strip=True)
            name = re.search(r'\bNXG\s+\d+\b', value, re.I)
            if name and MMA.search(value) and 'X-Zen Sports' in value and re.search(r'Greenville,\s*SC\b', value):
                yield name[0], value, 'X-Zen Sports, Greenville, SC', url, ''
    elif reader == 'cagezilla':
        pattern = rf'({DATE})\s*[^\w]+\s*(CageZilla\s+\d+)\b'
        for row in soup.select('.elementor-widget-container p'):
            for day, name in re.findall(pattern, row.get_text(' ', strip=True), re.I):
                yield name, day, 'The Salisbury Center, Manassas, VA', url, ''


def south_dakota_cards(source, url, soup):
    heading = soup.find(string=lambda s: s and s.strip() == 'Schedule of Approved Events')
    table = heading.find_parent('table') if heading else None
    if not table or [cell.get_text(strip=True) for cell in table.select('th[scope=col]')] != [
            'Date', 'Type', 'Location', 'Promoter']:
        raise ValueError('Missing approved South Dakota event schedule')
    for row in table.select('tr'):
        fields = [cell.get_text(' ', strip=True) for cell in row.select('td')]
        if len(fields) != 4:
            continue
        when, kind, city, promoter = fields
        if re.search(r'\b(?:cancell?ed|postponed|tentative|unapproved)\b', kind, re.I):
            continue
        sport = 'MMA' if MMA.search(kind) else 'Boxing' if kind.lower() == 'boxing' else None
        if sport and city and promoter:
            card = as_card('sd', source, url, f'{promoter} {sport}', when, city + ', SD')
            if card:
                yield dict(card, category=sport.lower(), sport_label=sport, listing_only=True)


def registry_commission_cards(state, source, url, html):
    """Check the active commission, then the physical address of each listed event."""
    code, region = COMMISSION_FEEDS[state]
    soup = BeautifulSoup(html, 'html.parser')
    selected = soup.select_one('select[name="commission"] option[selected]')
    if (url != f'https://combatreg.com/events/upcoming/commission/{code}'
            or not selected or selected.get('value') != url):
        raise ValueError(f'Unexpected commission schedule for {source}')
    rows = soup.select('#event-search tbody tr')
    if not rows:
        if soup.find(string=lambda s: s and s.strip() == 'No event(s)'):
            return []
        raise ValueError('Missing commission event table')
    cards = {}
    for row in rows:
        cells = row.find_all('td', recursive=False)
        if len(cells) < 3:
            raise ValueError('Incomplete commission event row')
        day, kind, name = (c.get_text(' ', strip=True) for c in cells[:3])
        sport = {'mma': 'mma', 'hybrid': 'mma', 'boxing': 'boxing'}.get(kind.lower())
        if not sport or re.search(r'\b(?:cancell?ed|postponed|tentative)\b', name, re.I):
            continue
        date = datetime.strptime(day, '%m/%d/%Y').date().isoformat()
        detail = link(cells[2], 'a[href]', url)
        identity = REGISTRY_EVENT.fullmatch(detail)
        data = json.loads(text(row, 'script[type="application/ld+json"]'))
        if (not identity or not name or data.get('@type') != 'SportsEvent'
                or unescape(data.get('name', '')) != name or data.get('url') != detail
                or data.get('startDate', '').split('T')[0] != date):
            raise ValueError('Inconsistent commission event details')
        location = data['location']
        address = location['address']
        # WCSC can sanction cards across state lines. Never infer the state from the commission alone.
        if not address.get('addressRegion', '').strip():
            raise ValueError('Missing commission event state')
        if address['addressRegion'].strip().casefold() not in (state, region.casefold()):
            continue
        city, venue = address['addressLocality'].strip(), unescape(location['name']).strip()
        if not city or not venue:
            raise ValueError('Missing commission event location')
        slug = 'registry-' + identity[1].lower()
        card = dict(slug=slug, state=state, category=sport, name=name, date=date, end_date=date,
                    venue=f'{venue}, {city}, {state.upper()}', source='Combat Registry', url=detail,
                    sport_label='MMA & other combat sports' if sport == 'mma' else 'Boxing')
        if slug in cards and cards[slug] != card:
            raise ValueError('Conflicting commission event revisions')
        cards[slug] = card
    return list(cards.values())


def venue_cards(state, source, url, soup, reader):
    rows = soup.select('.eventWrapper.rhpSingleEvent' if reader == 'delaware' else '.eventList__wrapper .eventItem')
    if not rows:
        raise ValueError('Missing venue calendar')
    for row in rows:
        if reader == 'delaware':
            name = text(row, 'a#eventTitle')
            if not MMA.search(name):
                continue
            detail = link(row, 'a#eventTitle', url)
            venue = text(row, '.venueLink')
            when = text(row, '.eventMonth') + ' ' + name
        else:
            name = text(row, '.title a')
            pattern = r'Combat Zone \d+\b' if reader == 'combat-zone' else r'MotorCity Cage Night\b'
            if not re.match(pattern, name, re.I):
                continue
            detail = link(row, '.title a', url)
            venue = 'SNHU Arena' if reader == 'combat-zone' else text(row, '.location')
            when = re.sub(r'\s*[,/]\s*', ', ', text(row, '.date'))
        if urlsplit(detail).netloc != urlsplit(url).netloc:
            continue
        card = as_card(state, source, detail, name, when, venue, link(row, 'a.tickets', url))
        if card:
            yield card
        elif not re.search(r'\b(?:postponed|cancelled|canceled)\b', name, re.I):
            raise ValueError('Incomplete fight details on venue calendar')


def html_schedule_cards(state, source, url, reader, html, *, fetch=None):
    if reader == 'registry-commission':
        return registry_commission_cards(state, source, url, html)
    soup = BeautifulSoup(html, 'html.parser')
    if not fetch and reader in ('combat-zone', 'cage-titans', 'solid-rock', 'oni', 'nef'):
        raise ValueError('This schedule requires supporting event pages')
    if reader == 'south-dakota':
        return list(south_dakota_cards(source, url, soup))
    if reader == 'combat-zone':
        # The promoter loads its calendar in JavaScript. Check the host arena directly.
        url = 'https://www.snhuarena.com/events'
        soup = BeautifulSoup(fetch(url), 'html.parser')
    if reader in ('combat-zone', '313', 'delaware'):
        return list(venue_cards(state, source, url, soup, reader))
    cards = {}
    for name, date_text, venue, detail, ticket in schedule_rows(soup, url, reader, fetch):
        card = as_card(state, source, detail, name, date_text, venue, ticket)
        if card:
            cards[card['slug']] = card
    if not cards:
        raise ValueError('No supported dated MMA listings in the source')
    return list(cards.values())

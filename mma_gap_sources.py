"""Source readers for states missing from the public MMA calendar."""
from datetime import datetime
from hashlib import sha256
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup


MONTH = r'(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
DATE = rf'{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+20\d{{2}}'
MMA = re.compile(r'\bMMA\b|mixed martial arts', re.I)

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
    ('mi', '313 Presents', 'https://www.313presents.com/events/detail/motorcity-cage-night-xxvii',
     r'MotorCity Cage Night\b'),
    ('mi', 'Visit Detroit', 'https://visitdetroit.com/events/motorcity-cage-night-xxvii/', ''),
    ('nh', 'Combat Zone MMA', 'https://www.czmma.com/', r'Combat Zone\s+\d+\b'),
    ('nm', 'APFC organizer tickets', 'https://www.eventbrite.com/e/apfc-28-new-mexico-fight-night-v-tickets-2005559149404', r'APFC\s+\d+\b'),
    ('nc', 'Fight For It', 'https://fightforitcompany.com/fight-events/', ''),
    ('ri', 'ASAP Fight League', 'https://asapfightleague.com/', ''),
    ('ri', 'CES Fights', 'https://cesfights.com/', ''),
    ('sd', 'South Dakota Athletic Commission', 'https://dlr.sd.gov/athleticcommission/', ''),
    ('tn', 'Tennessee SLUGFEST broadcast', 'https://combatsportsnow.com/event/tennessee-slugfest-15-new-year-same-violence',
     r'Tennessee SLUGFEST\s+\d+\b'),
    ('vt', 'DonnyBrooke Fight Promotions', 'https://www.joincombatconnect.com/event/bare-intentions-donnybrooke-fight-promotions-1f1u39',
     r'Bare Intentions\b'),
    ('wy', 'Wyoming Combat Sports Commission', 'https://mma.wyo.gov/announcements', ''),
)

EMPTY_SCHEDULE_SOURCES = (
    ('me', 'Combat Sports Authority of Maine', 'https://www.mainecombatsports.com/',
     'There are no approved upcoming events at this time'),
    ('nc', 'North Carolina Boxing and Combat Sports Commission',
     'https://www.ncdps.gov/about-dps/boards-and-commissions/nc-boxing-and-combat-sports-commission/bcsc-events',
     'No upcoming events currently scheduled'),
)

HTML_SCHEDULE_SOURCES = (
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


def schedule_rows(soup, url, reader):
    if reader == 'afc':
        for row in soup.select('.elementor-widget-wrap'):
            value = row.get_text(' ', strip=True)
            ticket = link(row, 'a[href*="aftontickets.com/afc"]', url)
            match = re.fullmatch(r'/afc(\d+)/?', urlsplit(ticket).path, re.I)
            if match and urlsplit(ticket).netloc == 'aftontickets.com' and 'SULLIVAN ARENA' in value.upper():
                yield f'AFC {match[1]}', value, 'Sullivan Arena, Anchorage, AK', url, ticket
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
        for row in soup.select('.events-list-row'):
            name, venue = text(row, '.el-name-link'), text(row, '.el-location')
            detail = link(row, '.el-name-link', url)
            known_mixed_card = name.casefold() == 'xfn 415' or MMA.search(row.get_text(' ', strip=True))
            if (known_mixed_card and re.fullmatch(r'XFN\s+\d+', name) and re.search(r',\s*OK\b', venue)
                    and urlsplit(detail).netloc == urlsplit(url).netloc):
                yield name, text(row, '.el-date'), venue, detail, link(row, 'a[data-track="get_tickets"]', url)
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


def html_schedule_cards(state, source, url, reader, html):
    soup = BeautifulSoup(html, 'html.parser')
    cards = {}
    for name, date_text, venue, detail, ticket in schedule_rows(soup, url, reader):
        card = as_card(state, source, detail, name, date_text, venue, ticket)
        if card:
            cards[card['slug']] = card
    if not cards:
        raise ValueError('No supported dated MMA listings in the source')
    return list(cards.values())

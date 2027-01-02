"""Readers for public promoter, venue and sanctioner calendars."""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import logging
import re
import ssl
from urllib.error import URLError
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from mma_discovery import fetch_source
from mma_gap_sources import MMA, as_card, day_from_text, link, text
from nationwide_store import STATES
from ufc_events import fetch_document


URLS = {
    '247 Fighting Championships': 'https://www.sunnydaysarena.com/',
    'Made Men Promotions': 'https://www.mademenpromotions.com/tickets',
    'Sparta Sports and Entertainment': 'https://nationalwesterncenter.com/venue/livestock-center-cobank-arena/',
}
MVP_URL = 'https://mostvaluablepromotions.com/events'
SPARTA_FEED = 'https://nationalwesterncenter.com/wp-json/tribe/events/v1/events/?venue=13548'
MISSOURI_SCHEDULE = 'https://pr.mo.gov/boards/athletics/Calendar.pdf'
MADE_MEN_BACKUP = 'https://www.sherdog.com/organizations/Made-Men-Promotions-13823'


def rows(html, selector):
    entries = BeautifulSoup(html, 'html.parser').select(selector)
    if not entries:
        raise ValueError('No supported event markup')
    return entries


def event_detail(source, target):
    host = urlsplit(source).hostname
    if urlsplit(target).hostname != host:
        raise ValueError('Unexpected calendar link')
    _, html = fetch_source(target, (host,))
    return BeautifulSoup(html, 'html.parser')


def sport_card(state, label, url, title, when, venue, ticket=''):
    card = as_card(state, label, url, title, when, venue, ticket)
    if card and MMA.search(title):
        return card
    if card and re.search(r'\bboxing\b', title, re.I):
        return dict(card, category='boxing', sport_label='Boxing')
    return None


def missouri_document():
    try:
        return fetch_document(MISSOURI_SCHEDULE, 'application/pdf')
    except URLError as error:
        if not isinstance(error.reason, ssl.SSLCertVerificationError) or error.reason.verify_code != 20:
            raise
    # pr.mo.gov sends only its leaf certificate. Supply DigiCert's published
    # intermediate for this request and still require a trusted root and hostname.
    issuer = fetch_document('https://cacerts.digicert.com/DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt',
                            'application/pkix-cert, application/octet-stream')
    if sha256(issuer).hexdigest() != 'c8025f9fc65fdfc95b3ca8cc7867b9a587b5277973957917463fc813d0b625a9':
        raise ValueError('Unexpected Missouri calendar issuer')
    context = ssl.create_default_context()
    context.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN
    context.load_verify_locations(cadata=issuer)
    return fetch_document(MISSOURI_SCHEDULE, 'application/pdf', context=context)


def missouri_cards():
    data = missouri_document()
    if not data.startswith(b'%PDF-'):
        raise ValueError('Missing Missouri commission PDF')
    try:
        document = PdfReader(BytesIO(data))
        if not 1 <= len(document.pages) <= 24:
            raise ValueError('Unexpected Missouri commission calendar length')
        pages = [page.extract_text() for page in document.pages]
    except PyPdfError as exc:
        raise ValueError('Unreadable Missouri calendar') from exc
    yield from missouri_rows(pages)


def missouri_rows(pages):
    found = False
    for page, content in enumerate(pages, 1):
        day = None
        for line in content.splitlines():
            value = line.strip()
            if re.fullmatch(r'[A-Za-z]+ \d{1,2}, 20\d{2}', value):
                day = day_from_text(value)
                continue
            match = re.fullmatch(
                r'\d+:\d{2} [AP]M - \d+:\d{2} [AP]M (MMA|Boxing) - (.+?) -\s*(.+?) - '
                r'\d+:\d{2}[ap]m -- (.+?, MO)', value)
            if not day or not match:
                continue
            found = True
            sport, venue, promotion, city = match.groups()
            title = 'Shamrock FC' if promotion == 'Shamrock Promotions' else f'{promotion} {sport}'
            card = as_card('mo', 'Missouri Office of Athletics', MISSOURI_SCHEDULE, title,
                           datetime.fromisoformat(day).strftime('%B %d, %Y'), f'{venue}, {city}')
            if card:
                yield dict(card, category=sport.lower(), sport_label=sport, listing_only=True,
                           url=f'{MISSOURI_SCHEDULE}#page={page}')
    if not found:
        raise ValueError('No dated Missouri commission events')


def _sparta_date(page, selector, attribute, visible):
    # The calendar drops the year from the visible date in January.
    tag = page.select_one(selector)
    if not tag:
        return day_from_text(visible)
    day = datetime.strptime(tag[attribute], '%Y-%m-%d')
    if day_from_text(visible + f', {day.year}') != day.date().isoformat():
        raise ValueError('Inconsistent Sparta date')
    return day.date().isoformat()


def sparta_feed(payload):
    """The venue publishes this feed alongside the calendar HTML."""
    feed = json.loads(payload)
    events = feed['events']
    if (not isinstance(events, list) or len(events) != feed['total']
            or feed['total_pages'] not in (0, 1)):
        raise ValueError('Incomplete Denver venue feed')
    for row in events:
        title = row['title'].strip()
        number = re.fullmatch(r'Sparta (\d+)', title)
        if not number or row['status'] != 'publish' or row['hide_from_listings']:
            continue
        venue = row['venue']
        start = datetime.fromisoformat(row['start_date'])
        if (row['url'] != f'https://nationalwesterncenter.com/event/sparta-{number[1]}/'
                or row['website'] != 'https://www.spartase.com/' or row['is_virtual']
                or row.get('event_status') in ('canceled', 'cancelled', 'postponed')
                or start.date() != datetime.fromisoformat(row['end_date']).date()
                or row['timezone'] != 'America/Denver' or venue['id'] != 13548
                or venue['venue'] != 'Livestock Center CoBank Arena'
                or venue['city'] != 'Denver' or venue['state'] != 'CO'):
            raise ValueError('Unverified Sparta venue feed')
        yield as_card('co', 'National Western Center', row['url'], title, start.strftime('%B %d, %Y'),
                      'Livestock Center CoBank Arena, Denver, CO')


def sparta(state, label, url, html):
    for row in rows(html, 'article.tribe-events-calendar-list__event'):
        title = text(row, 'h4 a')
        number = re.fullmatch(r'Sparta (\d+)', title)
        if not number:
            continue
        target = link(row, 'h4 a', url)
        venue = text(row, '.tribe-events-calendar-list__event-venue-title')
        location = text(row, '.tribe-events-calendar-list__event-venue-address')
        when = text(row, '.tribe-event-date-start')
        if (target != f'https://nationalwesterncenter.com/event/sparta-{number[1]}/'
                or venue != 'Livestock Center CoBank Arena' or not location.endswith(', Denver, CO, United States')):
            raise ValueError('Unverified Sparta venue')
        day = _sparta_date(row, 'time[datetime]', 'datetime', when)
        detail = event_detail(url, target)
        detail_day = _sparta_date(detail, 'abbr.tribe-events-start-date[title]', 'title',
                                  text(detail, 'abbr.tribe-events-start-date') or detail.get_text(' ', strip=True))
        if (not detail.select_one('a[href="https://www.spartase.com/"]')
                or not any(h.get_text(' ', strip=True) == title for h in detail.select('h2'))
                or not day or detail_day != day):
            raise ValueError('Inconsistent Sparta details')
        card = as_card(state, 'National Western Center', target, title,
                       datetime.fromisoformat(day).strftime('%B %d, %Y'), f'{venue}, Denver, CO')
        if card:
            yield card


def combat_night(state, label, url, html):
    # The promoter announces cities before releasing individual venues.
    for entry in rows(html, '.ev-r, li[class^="s"] span[class$="-c"]'):
        venue = ''
        if 'ev-r' in entry.get('class', ()):
            when, city = text(entry, '.ev-d'), text(entry, '.ev-c')
            if re.search(r'\b(?:cancelled|canceled|postponed)\b', entry.get_text(' ', strip=True), re.I):
                continue
            poster = entry.select_one('.ev-p img[src]')
            if poster:
                match = re.search(r'/cn-([a-z-]+)-(\d{4}-\d{2}-\d{2})-portrait', poster['src'])
                if not match or match[1] != city.lower().replace(' ', '-'):
                    raise ValueError('Unconfirmed Combat Night poster')
                when = when if day_from_text(when) else when + ', ' + match[2][:4]
                if day_from_text(when) != match[2]:
                    raise ValueError('Inconsistent Combat Night date')
                venue = text(entry, '.ev-v')
            if not city or not day_from_text(when):
                raise ValueError('Incomplete Combat Night date or city')
        else:
            when, _, city = entry.get_text(' ', strip=True).partition(': ')
        if city not in ('Orlando', 'Fort Lauderdale', 'Tallahassee', 'Gainesville',
                        'Jacksonville', 'Kissimmee', 'Tampa', 'Miami'):
            continue
        location = f'{venue}, {city}, FL' if venue and 'coming soon' not in venue.lower() else f'{city}, FL'
        card = as_card(state, label, url, f'Combat Night {city}', when, location)
        if card:
            yield dict(card, listing_only=True)


def gamebred(state, label, url, html):
    for anchor in rows(html, 'h2 a[href*="/events/"]'):
        detail = anchor['href']
        section = anchor.find_parent(class_='elementor-widget-wrap')
        if not detail.startswith(url) or not section:
            continue
        fields = [h.get_text(' ', strip=True) for h in section.select('h2')]
        if len(fields) != 3 or not fields[2].endswith(' • FLORIDA'):
            continue
        city = fields[2].split(' • ')[0].title()
        card = as_card(state, label, detail, 'Gamebred FC: ' + fields[0], fields[1], f'{city}, FL')
        if card:
            yield dict(card, listing_only=True)


def gamebred_tickets(state, label, url, html):
    content = BeautifulSoup(html, 'html.parser').get_text(' ', strip=True)
    if 'Gamebred Fighting Championship' in content and 'No active events found for this group.' in content:
        return []
    raise ValueError('No supported event markup')


def fighting_alliance(state, label, url, html):
    # FAC serves the event in the script linked by its landing page. Read
    # only the public fields and check them against the HTML announcement.
    soup = BeautifulSoup(html, 'html.parser')
    script = soup.select_one('script[type="module"][src^="/assets/index-"]')
    description = soup.select_one('meta[name="description"][content]')
    if not script or not description or not re.fullmatch(r'/assets/index-[\w-]+\.js', script['src']):
        raise ValueError('Missing FAC schedule')
    _, bundle = fetch_source(urljoin(url, script['src']), (urlsplit(url).hostname,))
    match = re.search(r'\{name:"(FAC \d+)",dateLabel:"([^"]+)",[^{}]{0,160}?'
                      r'venue:"([^"]+)",city:"([^"]+, MO)",[^{}]{0,160}?countdownIso:"(\d{4}-\d\d-\d\d)T', bundle)
    if not match:
        raise ValueError('Missing FAC event details')
    title, when, venue, city, countdown_day = match.groups()
    if (day_from_text(when) != countdown_day or day_from_text(description['content']) != countdown_day
            or title not in description['content'] or venue not in description['content']):
        raise ValueError('FAC announcement and event details disagree')
    if not re.search(r'\b(?:cancell?ed|postponed|tentative)\b', description['content'], re.I):
        card = as_card(state, label, url, title, when, f'{venue}, {city}')
        if card:
            yield card


def mvp_cards():
    _, html = fetch_source(MVP_URL, (urlsplit(MVP_URL).hostname,))
    for row in rows(html, '.event-card.event-upcoming.event-boxing, main article[data-series][data-reveal]'):
        if row.name == 'article':
            # The current site repeats each event for desktop and mobile. Only the
            # compact card has both the sport and a single venue · city, state line.
            if row['data-series'] not in ('mvpw', 'mvp') or 'Boxing' not in row.stripped_strings:
                continue
            target = link(row, 'a[aria-label][href]', MVP_URL)
            event = re.fullmatch(r'https://mostvaluablepromotions\.com/events/'
                                 r'((mvpw?)-(\d+)-[a-z0-9-]+?)(?:-(\d{4}-\d{2}-\d{2}))?', target)
            if not event or event[2] != row['data-series']:
                raise ValueError('Unrecognized MVP event link')
            when = text(row, 'p span')
            if event[4]:
                day = datetime.fromisoformat(event[4])
            else:
                # Undated permalinks use the full date from the corresponding
                # desktop card. Never assume the current year at rollover.
                desktop = row.find_parent('main').select_one(
                    f'article:not([data-series]):has(a[href="{target}"])')
                if not desktop:
                    raise ValueError('Missing MVP year')
                day = datetime.strptime(text(desktop, 'p'), '%b %d %a · %Y')
            if when.upper() != f'{day:%b} {day.day}'.upper():
                raise ValueError('Inconsistent MVP date')
            location = next((p.get_text(' ', strip=True) for p in row.select('p') if ' · ' in p.text), '')
            venue, _, region = location.rpartition(', ')
            if ' · ' not in venue or not region:
                raise ValueError('Missing MVP venue')
            state = next((key for key, name in STATES.items() if region in (key.upper(), name)), '')
            if not state:
                continue
            title = row.select_one('a[aria-label]')['aria-label'].strip()
            if not title or title not in row.stripped_strings:
                raise ValueError('Inconsistent MVP title')
            name = f'{event[2].upper()} {event[3]} - {title}'
            # Keep the historical slug across MVP's domain and permalink migration.
            identity = f'https://www.mostvaluablepromotions.com/event/{event[1]}/'
            card = as_card(state, 'Most Valuable Promotions', identity, name, day.strftime('%B %d, %Y'),
                           venue.replace(' · ', ', ') + ', ' + state.upper())
            if card:
                yield dict(card, url=target, category='boxing', sport_label='Boxing')
            continue
        name = text(row, 'p')
        when = text(row, 'h2')
        target = link(row, 'a[href^="https://www.mostvaluablepromotions.com/event/"]', MVP_URL)
        place = next((p.get_text(' ', strip=True) for p in row.select('p') if '📍' in p.get_text()), '')
        venue = place.removeprefix('📍').strip()
        region = venue.rsplit(', ', 1)[-1].lower()
        if region in STATES and target:
            card = as_card(region, 'Most Valuable Promotions', target, name, when, venue)
            if card:
                yield dict(card, category='boxing', sport_label='Boxing')


def boxlab(state, label, url, html):
    # BoxLab lists partner cards even when they take place outside Florida.
    # Match MVP's own event number and date to determine the venue.
    partner_cards = None
    for row in rows(html, 'article.eventlist-event--upcoming'):
        name = text(row, '.eventlist-title-link')
        when = text(row, 'time.event-date')
        target = link(row, 'a.eventlist-title-link', url)
        if not target.startswith(url + '/') or not day_from_text(when):
            continue
        partner = re.match(r'MVPW?[- ](\d+)\b', name, re.I)
        if partner:
            if partner_cards is None:
                partner_cards = list(mvp_cards())
            for card in partner_cards:
                if (card['date'] == day_from_text(when)
                        and re.match(rf'MVPW?[- ]{partner[1]}\b', card['name'], re.I)):
                    yield dict(card, lineup_sources=[(label, target)])
        else:
            venue = text(row, '.eventlist-meta-location')
            if re.search(r', FL(?: \d{5})?$', venue):
                card = as_card(state, label, target, name, when, venue)
                if card:
                    yield dict(card, category='boxing', sport_label='Boxing')


def iska(state, label, url, html):
    # A US city on this international index is insufficient to determine the state.
    for page in range(1, 6):
        if page > 1:
            html = fetch_source(f'{url}upcoming/page/{page}/', (urlsplit(url).hostname,))[1]
        soup = BeautifulSoup(html, 'html.parser')
        entries = soup.select('article.event-card')
        if not entries:
            raise ValueError('No supported event markup')
        for entry in entries:
            location = text(entry, '.event-card-location')
            if not location.endswith(', United States') or not MMA.search(text(entry, '.world-news-card-meta')):
                continue
            target = link(entry, 'a[href^="/events/"]', url)
            if not target:
                continue
            detail = event_detail(url, target)
            heading = text(detail, '.event-detail-header h1')
            when = text(entry, 'time')
            body = text(detail, '.world-news-article-body p')
            if (heading != text(entry, 'h2') or day_from_text(when) != day_from_text(body)
                    or not MMA.search(text(detail, '.event-detail-header'))):
                continue
            city = location.split(',')[0]
            address = re.search(r', at (.{2,100}?) in ' + re.escape(city) + r', ([A-Za-z ]+)\.', body)
            if address:
                region = next((code for code, name in STATES.items() if name == address[2]), None)
                if region:
                    venue = f'{address[1]}, {city}, {region.upper()}'
                    card = as_card(region, label, target, heading, when, venue)
                    if card:
                        yield card
        if not soup.select_one(f'a[href="/events/upcoming/page/{page + 1}/"]'):
            break


def canterbury(state, label, url, html):
    for row in rows(html, 'article.event-article'):
        title = text(row, '.event-title-h2')
        when = text(row, '.events-date .line')
        if not title or not day_from_text(when):
            raise ValueError('Missing venue calendar fields')
        ticket = link(row, 'a.purchase-ticket-btn', url)
        card = sport_card(state, label, url, title, when, 'Canterbury Park, Shakopee, MN', ticket)
        if card:
            yield card


def treasure_island(state, label, url, html):
    for row in rows(html, '.event-list a.event-item[href]'):
        title = text(row, '.event-item__heading')
        when = row.select_one('time[datetime]')
        room = text(row, '.event-item__list .li-marker')
        if not title or not when or not room:
            raise ValueError('Missing venue calendar fields')
        day = datetime.strptime(when['datetime'][:10], '%Y-%m-%d')
        if not row['href'].startswith(url):
            continue
        venue = f'{room}, Treasure Island Resort & Casino, Welch, MN'
        card = sport_card(state, label, row['href'], title, day.strftime('%B %d, %Y'), venue)
        if card:
            yield card


def cage_fury(state, label, url, html):
    links = rows(html, 'a[href^="/tickets/cage-fury-"][href*="-mma-"]')
    for path in dict.fromkeys(row['href'] for row in links):
        match = re.fullmatch(r'/tickets/cage-fury-(\d+)-[a-z0-9-]+/?', path)
        if not match:
            continue
        title = f'CFFC {match[1]}'
        target = url.rstrip('/') + path
        detail = event_detail(url, target)
        if text(detail, 'h1.ProductItem-details-title') != title + ' Tickets':
            raise ValueError('Unexpected Cage Fury ticket listing')
        venue = next((p.get_text(' ', strip=True)[6:].strip() for p in detail.select('p')
                      if p.get_text(' ', strip=True).startswith('VENUE:')), '')
        region = re.search(r', ([A-Z]{2}) \d{5}\b', venue)
        if not region or region[1].lower() not in STATES:
            raise ValueError('Unconfirmed Cage Fury venue')
        card = as_card(region[1].lower(), label, target, title, text(detail, 'h2'), venue, target)
        if card:
            yield card


def made_men(state, label, url, html):
    for row in rows(html, '.wixui-repeater [role="listitem"]'):
        title = text(row, 'h2, h5')
        target = link(row, 'a[href*="/eventdetails/"]', url)
        if not target or not title or not day_from_text(row.get_text(' ', strip=True)):
            raise ValueError('Incomplete Made Men listing')
        detail = event_detail(url, target)
        venue = next((p.get_text(' ', strip=True) for p in detail.select('p')
                      if re.search(r', [A-Z]{2} \d{5}\b', p.get_text(' ', strip=True))), '')
        if not venue or title != text(detail, 'h1'):
            raise ValueError('Unverified Made Men details')
        if re.search(r', OH \d{5}\b', venue):
            card = sport_card(state, label, target, title, row.get_text(' ', strip=True), venue)
            if card:
                yield card


def made_men_schedule(state, label, url, fetch_html, *, on_fallback=None):
    """Use only the promotion's upcoming MMA tab if its own DNS or tickets page fails."""
    try:
        return list(made_men(state, label, url, fetch_html(url)))
    except (OSError, ValueError) as exc:
        logging.getLogger(__name__).warning('%s: %s unavailable (%s), checking Sherdog',
                                            state, label, type(exc).__name__)
    page = BeautifulSoup(fetch_html(MADE_MEN_BACKUP), 'html.parser')
    count = re.match(r'Made Men Promotions has (\d+) upcoming events?\b', text(page, '.organization-description'))
    entries = page.select('#upcoming_tab tr[itemtype$="/Event"]')
    if not count or len(entries) != int(count[1]):
        raise ValueError('Incomplete Made Men backup schedule')
    cards = []
    for row in entries:
        target = link(row, 'a[itemprop="url"]', MADE_MEN_BACKUP)
        name = text(row, '[itemprop="name"]')
        venue = text(row, '[itemprop="location"]')
        stamp = row.select_one('meta[itemprop="startDate"][content]')
        day = day_from_text(text(row, '.calendar-date'))
        if (not re.fullmatch(r'https://www\.sherdog\.com/events/Made-Men-Promotions-[\w-]+-\d+', target)
                or not name.startswith('Made Men Promotions - ') or venue.count(',') < 2
                or not day or not stamp or stamp['content'][:10] != day):
            raise ValueError('Unverified Made Men backup listing')
        if venue.endswith(', Ohio, United States'):
            card = sport_card(state, 'Sherdog', target, name.removeprefix('Made Men Promotions - '),
                              text(row, '.calendar-date'), venue.removesuffix(', United States'))
            if card:
                cards.append(dict(card, listing_only=True))
    if on_fallback:
        on_fallback('Sherdog')
    return cards


def legends_fight_series(state, label, url, html):
    """Use the promoter's dated Ohio cards, excluding its undated and multi-day teasers."""
    for anchor in rows(html, 'main .wp-block-column a[href*="/event-card/"]'):
        row = anchor.find_parent(class_='wp-block-column')
        location = row.get_text(' ', strip=True)
        if not re.search(r',\s*[A-Z]{2}\b', location):
            raise ValueError('Missing Legends Fight Series state')
        if not re.search(r',\s*OH\b', location):
            continue
        if re.search(r'\b(cancelled|canceled|postponed)\b', location, re.I):
            continue
        target = urljoin(url, anchor['href'])
        if target.endswith('/event-card/march-arnold-classic/'):
            # The promoter lists multiple nights with no sport-specific dates.
            continue
        match = re.fullmatch(r'https://legendsfightseries\.com/event-card/([a-z]+)-(\d{1,2})-(boxing|mma)/', target)
        if not match or not re.search(rf'\b{match[3]}\b', location, re.I):
            raise ValueError('Unverified Legends Fight Series listing')
        detail = event_detail(url, target)
        fields = [v.get_text(' ', strip=True) for v in detail.select('.is-acf-field > .value')
                  if v.get_text(strip=True)]
        if len(fields) < 3 or not fields[1].endswith(', OH'):
            raise ValueError('Incomplete Legends Fight Series details')
        title, venue, when = fields[:3]
        day = day_from_text(when)
        if (not day or day_from_text(f'{match[1]} {match[2]}, {day[:4]}') != day
                or not re.search(rf'\b{match[3]}\b', text(detail, 'title'), re.I)):
            raise ValueError('Inconsistent Legends Fight Series date or sport')
        ticket = link(detail, 'a[href^="https://www.ticketor.com/legendsfightseries/tickets/"]', target)
        card = as_card(state, label, target, f'{label}: {title}', when, venue, ticket)
        if card and not re.search(r'\b(cancelled|canceled|postponed)\b', ' '.join(fields), re.I):
            yield dict(card, category=match[3], sport_label='Boxing' if match[3] == 'boxing' else 'MMA')


def ego_combat(state, label, url, html):
    for row in rows(html, '.event__content__titles'):
        name = text(row, '.event__title')
        target = link(row, '.event__title a', url)
        venue = text(row, '.event-meta__location')
        if not name or not venue:
            raise ValueError('Incomplete Ego Combat listing')
        if not name.startswith('Ego Fight Series') or venue != 'The Piqua Center, 45356':
            continue
        if not re.fullmatch(r'https://www\.tickettailor\.com/events/egocombat/\d+', target):
            raise ValueError('Unexpected Ego Combat link')
        detail = event_detail(url, target)
        when = text(row, '.event-meta__date').replace(' ,', ',')
        if (not day_from_text(when) or text(detail, 'h1') != name
                or text(detail, '.hero__meta .event-meta__location') != venue
                or text(detail, '.hero__meta .event-meta__date').replace(' ,', ',') != when
                or 'MMA bouts are sanctioned under The Ohio Athletic Commission' not in detail.get_text(' ', strip=True)):
            raise ValueError('Unverified Ego Combat details')
        card = as_card(state, label, target, name, when, 'The Piqua Center, Piqua, OH', target)
        if card and not re.search(r'\b(cancelled|canceled|postponed)\b', detail.get_text(' ', strip=True), re.I):
            yield card


def caged_thunder(state, label, url, html):
    for row in rows(html, '.icon-box-body'):
        title = text(row, 'h3.title')
        if not re.fullmatch(r'Caged Thunder \d+', title):
            continue
        raw_date, _, venue = text(row, '.icon-box-description').partition(' ')
        if re.search(r', OH \d{5}\b', venue):
            day = datetime.strptime(raw_date, '%m/%d/%Y')
            card = as_card(state, label, url, title, day.strftime('%B %d, %Y'), venue)
            if card:
                yield card


def sunny_days(state, label, url, html):
    for row in rows(html, '.event.desktop .event-card'):
        title = text(row, '.main-title-hover')
        ticket = link(row, 'a[href^="https://www.tixr.com/groups/247fighting/events/"]', url)
        if title.startswith('247 ') and ticket:
            card = sport_card(state, label, url, title, text(row, '.date-info'),
                              'Sunny Days Arena, North Versailles, PA', ticket)
            if card:
                yield card


def national_fighting(state, label, url, html):
    for row in rows(html, 'li.list-item'):
        title = text(row, '.list-item-content__title')
        number = re.fullmatch(r'NFC #(\d+)', title)
        target = link(row, 'a[href]', url)
        if not number or target != url + 'nfc' + number[1]:
            continue
        detail = event_detail(url, target)
        prefix = '.nfc' + number[1]
        venue = text(detail, prefix + '-venue-title')
        if (text(detail, 'h1') == title and venue.endswith(' Atlanta')
                and MMA.search(text(detail, prefix + '-hero'))):
            card = as_card(state, label, target, title, text(detail, prefix + '-date'),
                           venue + ', GA', link(detail, prefix + '-ticket', target))
            if card:
                yield card


READERS = {
    'Sparta Sports and Entertainment': sparta,
    'Combat Night': combat_night,
    'Gamebred Fighting Championship schedule': gamebred,
    'Gamebred Fighting Championship tickets': gamebred_tickets,
    'ISKA sanctioner event listings': iska,
    'BoxLab Promotions': boxlab,
    'Canterbury Park': canterbury,
    'Treasure Island Resort & Casino': treasure_island,
    'Fighting Alliance Championship': fighting_alliance,
    'Cage Fury Fighting Championships': cage_fury,
    'Made Men Promotions': made_men,
    'Legends Fight Series': legends_fight_series,
    'Ego Combat': ego_combat,
    'Caged Thunder': caged_thunder,
    '247 Fighting Championships': sunny_days,
    'National Fighting Championship': national_fighting,
}

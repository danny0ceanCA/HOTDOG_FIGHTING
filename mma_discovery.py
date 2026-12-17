"""Bounded discovery and deterministic fallback readers for regional MMA sources."""
from datetime import datetime
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
from ipaddress import ip_address
import re
import socket
from time import monotonic
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from mma_gap_sources import DATE, MMA, day_from_text
from nationwide_store import GAP_STATES, STATES


TICKET_HOSTS = ('eventbrite.com', 'fightertix.com', 'aftontickets.com', 'ticketmaster.com',
                'combatsportsnow.com', 'joincombatconnect.com', 'smoothcomp.com')
TKOTIX_MMA = 'https://tkotix.com/mma/'
EVENT_PATH = re.compile(r'/(?:events?|schedule|calendar|upcoming|fight-cards?|tickets?|shows?)(?:/|$)|\.ics$', re.I)
EXCLUDED = re.compile(r'\b(?:cancel(?:l)?ed|postponed|tentative|weigh[ -]?ins?|tryouts?|tbd|tba)\b', re.I)
EMPTY = re.compile(r'\b(?:no (?:approved )?upcoming events|no events currently scheduled)\b', re.I)
MAX_LINKS = 5


def source_owner(url):
    host = (urlsplit(url).hostname or '').split('.')
    return '.'.join(host[-2:])


def candidate_url(value):
    try:
        host = (urlsplit(value).hostname or '').removeprefix('www.')
    except (TypeError, ValueError):
        return '', ''
    if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,24}', host):
        return '', ''
    if host.rsplit('.', 1)[-1] in ('local', 'localhost', 'internal', 'test', 'invalid', 'example'):
        return '', ''
    return allowed_url(value, (host,)), host


def comparable(value):
    return ' '.join(re.findall(r'[^\W_]+', value.casefold()))


def matching_title(first, second):
    shorter, longer = sorted((comparable(first), comparable(second)), key=len)
    return bool(shorter and (shorter == longer or (len(shorter) >= 8 and longer.startswith(shorter + ' '))))


def tkotix_leads(html):
    grid = BeautifulSoup(html, 'html.parser').select_one('#tko-grid-mma')
    if grid is None:
        raise ValueError('Missing TKOTIX MMA event grid')
    for item in grid.select('.tko-card'):
        anchor = item.select_one('.tko-title a[href]')
        date_node = item.select_one('.tko-date')
        venue_node = item.select_one('.tko-loc h4')
        address_node = item.select_one('.tko-loc p')
        if not all((anchor, date_node, venue_node, address_node)):
            continue
        name, when, venue, address = (node.get_text(' ', strip=True)
                                      for node in (anchor, date_node, venue_node, address_node))
        local_region = re.search(r',\s*([A-Z]{2})(?=\s+\d{5}\b|\s*$)', address)
        day = local_day(when)
        url, host = candidate_url(anchor['href'])
        if (not day or not local_region or local_region[1].lower() not in STATES or not name or not venue
                or EXCLUDED.search(name + ' ' + when) or not url or source_owner(url) == 'tkotix.com'
                or urlsplit(url).path in ('', '/')):
            continue
        yield dict(name=name, date=day, venue=venue, state=local_region[1].lower(), url=url, host=host)


def event_page(state, event, html, *, require_mma=True):
    """Check facts from a specific event detail page, independent of search snippets."""
    soup = BeautifulSoup(html, 'html.parser')
    for node in soup.select('nav, footer, aside, script, style, [aria-label="Past Events"]'):
        node.decompose()
    root = soup.select_one('main') or soup
    name = comparable(event['name'])
    if not name or not any(comparable(heading.get_text(' ', strip=True)) == name for heading in root.select('h1, h2')):
        return None
    visible = root.get_text(' ', strip=True)
    dates = {local_day(match[0]) for match in re.finditer(rf'{DATE}|\b20\d{{2}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}/\d{{1,2}}/20\d{{2}}\b',
                                                         visible, re.I)}
    dates.update(local_day(node.get('datetime', '')) for node in root.select('time[datetime]'))
    venue = comparable(event['venue'])
    if (event['date'] not in dates or not venue or f' {venue} ' not in f' {comparable(visible)} '
            or (require_mma and not MMA.search(visible))
            or not re.search(rf',\s*(?:{re.escape(STATES[state])}|{state})(?=\s|[,.)]|$)', visible, re.I)
            or re.search(r'\b(?:event (?:is |was |has been )?(?:cancell?ed|postponed)|(?:cancell?ed|postponed) event)\b',
                         visible, re.I)):
        return None
    return root


def matchup_rows(root, sport='mma'):
    style = r'(?:mma|mixed martial arts)' if sport == 'mma' else 'boxing'
    other = 'boxing' if sport == 'mma' else r'(?:mma|mixed martial arts)'
    for node in root.select('li, tr, p, [class*="bout"], [class*="matchup"]'):
        row = comparable(node.get_text(' ', strip=True))
        if (len(row) <= 180 and re.search(rf'\b{style}\b', row)
                and row.count(' vs ') == 1
                and not re.search(rf'\b(?:results?|defeated|won|previous|cancell?ed|postponed|kickboxing|{other}|hockey)\b',
                                  row)):
            yield row


def allowed_url(value, domains):
    if not isinstance(value, str) or len(value) > 1024 or any(ord(char) < 33 for char in value):
        return ''
    try:
        url = urlsplit(value)
        host = url.hostname or ''
        if (url.scheme != 'https' or url.username or url.password or url.port not in (None, 443)
                or not any(host == domain or host.endswith('.' + domain) for domain in domains)):
            return ''
        return urlunsplit(('https', host, url.path or '/', url.query, ''))
    except ValueError:
        return ''


def allowed_link(page, target, domains):
    try:
        return allowed_url(urljoin(page, target), domains)
    except ValueError:
        return ''


def fetch_source(url, domains):
    """Check every redirect and connect to a validated public IP while keeping TLS hostname checks."""
    for _ in range(3):
        url = allowed_url(url, domains)
        if not url:
            raise ValueError('unsupported-url')
        parts = urlsplit(url)
        addresses = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
        public = sorted({ip_address(item[4][0]) for item in addresses},
                        key=lambda address: address.version)
        if not public or any(not address.is_global or address.is_multicast for address in public):
            raise ValueError('non-public-address')
        with_connection = HTTPSConnection(parts.hostname, timeout=6)
        with_connection._create_connection = lambda address, timeout, source: socket.create_connection(
            (str(public[0]), address[1]), timeout, source)
        try:
            path = urlunsplit(('', '', parts.path, parts.query, ''))
            with_connection.request('GET', path, headers={'User-Agent': 'HotdogFighting/1.0 (public event reader)',
                                                           'Accept': 'text/html, text/calendar, text/plain, text/csv, application/octet-stream'})
            response = with_connection.getresponse()
            if response.status in (301, 302, 303, 307, 308) and response.getheader('Location'):
                url = allowed_link(url, response.getheader('Location'), domains)
                continue
            if response.status != 200:
                raise ValueError(f'http-{response.status}')
            body, deadline = bytearray(), monotonic() + 10
            while chunk := response.read1(64 * 1024):
                body.extend(chunk)
                if len(body) > 2 * 1024 * 1024:
                    raise ValueError('page-too-large')
                if monotonic() >= deadline:
                    raise TimeoutError('Source download deadline exceeded')
            return url, body.decode('utf-8', errors='replace')
        except HTTPException as exc:
            raise OSError('HTTP response failed') from exc
        finally:
            with_connection.close()
    raise ValueError('redirect-limit')


def linked_sources(url, html, domains):
    soup = BeautifulSoup(html, 'html.parser')
    candidates = {}
    for tag in soup.select('a[href], iframe[src], link[href]'):
        child = allowed_link(url, tag.get('href') or tag.get('src'), domains)
        if not child or child == url:
            continue
        path = urlsplit(child).path
        if EVENT_PATH.search(path) or tag.get('type') == 'text/calendar':
            candidates.setdefault(child, None)
    return list(candidates)[:MAX_LINKS]


def local_day(value):
    value = value.strip()
    for fmt, length in (('%Y-%m-%d', 10), ('%Y%m%d', 8), ('%m/%d/%Y', len(value))):
        try:
            return datetime.strptime(value[:length], fmt).date().isoformat()
        except ValueError:
            continue
    return day_from_text(value)


def state_in_location(value, state):
    region = re.escape(STATES[state])
    return bool(re.search(rf'(?:,\s*|\b)(?:{region})(?:\s+\d{{5}}\b|\s*(?:,|$))', value, re.I)
                or re.search(rf',\s*{state.upper()}(?:\s+\d{{5}}\b|\s*(?:,|$))', value))


def fallback_cards(state, label, url, html, domains):
    """Accept only fields tied to the same event, with explicit local venue, date and sport."""
    rows = []
    if html.lstrip().startswith('BEGIN:VCALENDAR'):
        content = re.sub(r'\r?\n[ \t]', '', html)
        for event in re.findall(r'BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT', content, re.S):
            fields = dict(re.findall(r'^([A-Z-]+)(?:;[^:\r\n]*)?:(.*?)(?:\r)?$', event, re.M))
            location = fields.get('LOCATION', '').replace(r'\,', ',')
            rows.append((fields.get('SUMMARY', ''), fields.get('DTSTART', ''), location, location,
                         ' '.join(fields.get(key, '') for key in ('CATEGORIES', 'DESCRIPTION', 'STATUS')), url))
    else:
        soup = BeautifulSoup(html, 'html.parser')
        for node in soup.select('[itemscope][itemtype$="/Event"], [itemscope][itemtype$="/SportsEvent"]'):
            def field(key):
                element = node.select_one(f'[itemprop="{key}"]')
                return (element.get('content') or element.get('datetime') or element.get_text(' ', strip=True)) if element else ''
            rows.append((field('name'), field('startDate'), field('location'),
                         field('addressRegion') or field('address') or field('location'),
                         field('description') + ' ' + field('eventStatus'), url))
        for table in soup.select('table'):
            headers = [cell.get_text(' ', strip=True).lower() for cell in table.select('tr th')]
            fields = []
            for aliases in (('event', 'event name', 'card', 'name'), ('date', 'event date'),
                            ('venue', 'location', 'venue/location'), ('state', 'city/state', 'address'),
                            ('sport', 'discipline', 'type')):
                fields.append(next((headers.index(alias) for alias in aliases if alias in headers), None))
            name, day, venue, location, sport = fields
            if None in (name, day, venue):
                continue
            for row in table.select('tr'):
                cells = row.find_all('td', recursive=False)
                if len(cells) != len(headers):
                    continue
                values = [cell.get_text(' ', strip=True) for cell in cells]
                anchor = cells[name].select_one('a[href]')
                detail = allowed_link(url, anchor['href'], domains) if anchor else ''
                rows.append((values[name], values[day], values[venue],
                             values[location] if location is not None else values[venue],
                             values[sport] if sport is not None else '', detail or url))
    for name, date_text, venue, location, discipline, detail in rows:
        day = local_day(date_text)
        if (not day or not name or not venue or EXCLUDED.search(' '.join((name, venue, discipline)))
                or not MMA.search(name + ' ' + discipline)
                or not (location.casefold() == state or state_in_location(location, state))):
            continue
        identity = sha256(f'{state}:{name.casefold()}:{day}'.encode()).hexdigest()[:18]
        yield dict(slug=f'{state}-discovered-{identity}', state=state, category='mma', sport_label='MMA',
                   name=name[:180], date=day, end_date=day, venue=venue[:200], source=label, url=detail,
                   listing_only=detail == url)


def explicitly_empty(html):
    return bool(EMPTY.search(BeautifulSoup(html, 'html.parser').get_text(' ', strip=True)))

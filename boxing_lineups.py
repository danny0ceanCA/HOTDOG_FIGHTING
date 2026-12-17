"""Read public, sanctioned Match My Boxer sheets."""
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from mma_discovery import comparable, fetch_source, local_day
from nationwide_store import STATES


BASE_URL = 'https://www.matchmyboxer.com/'
SHEET_CACHE = 'boxing:matchmyboxer-sheets'


def sheet_url(url):
    parts = urlsplit(url)
    if (parts.scheme == 'https' and parts.netloc in ('matchmyboxer.com', 'www.matchmyboxer.com')
            and re.fullmatch(r'/bout_sheet/\d+/?', parts.path)):
        return urljoin(BASE_URL, parts.path)
    return ''


def sheet_table(soup, name):
    heading = next((node for node in soup.select('h3') if node.get_text(' ', strip=True) == name), None)
    if heading is None:
        return None
    node = heading.find_next(['table', 'h3'])
    return node if node and node.name == 'table' else None


def read_sheet(html):
    soup = BeautifulSoup(html, 'html.parser')
    details = sheet_table(soup, 'Event Details')
    if details is None:
        raise ValueError('Missing public boxing event details')
    rows = details.select('tr')
    if not rows or [cell.get_text(' ', strip=True) for cell in rows[0].select('th')] != [
            'Date', 'Name', 'Type', 'Address', 'Contact']:
        raise ValueError('Unsupported boxing event details')
    fields = rows[1].find_all('td', recursive=False) if len(rows) > 1 else []
    if len(fields) != 5:
        raise ValueError('Incomplete boxing event details')
    day, title, sanction, address = (cell.get_text(' ', strip=True) for cell in fields[:4])
    day = local_day(day)
    sanctioned = re.fullmatch(r'Sanctioned\s+([\w-]+)', sanction, re.I)
    region = re.search(r'\b([A-Z]{2})\s*,?\s*\d{5}(?:-\d{4})?\s*$', address)
    if not day or not sanctioned or not region or region[1].lower() not in STATES or not title:
        return None, []
    event_id = sanctioned[1].split('-')[-1]
    event = dict(date=day, name=title, state=region[1].lower(),
                 sanction=event_id if re.fullmatch(r'\d{6}', event_id) else '')
    table = sheet_table(soup, 'Confirmed Matchups')
    bouts = []
    if table is not None:
        rows = table.select('tr')
        columns = rows[0].select('th') if rows else []
        names = [index for index, cell in enumerate(columns) if cell.get_text(' ', strip=True) == 'Name']
        if len(names) != 2:
            raise ValueError('Unsupported confirmed boxing matchup table')
        red, blue = names
        seen = set()
        for row in rows[1:]:
            cells = row.find_all('td', recursive=False)
            if len(cells) <= blue:
                continue
            first, second = (cells[index].get_text(' ', strip=True) for index in (red, blue))
            pair = tuple(sorted((comparable(first), comparable(second))))
            if (first.casefold() in ('tbd', 'tba', 'to be announced', 'to be determined')
                    or second.casefold() in ('tbd', 'tba', 'to be announced', 'to be determined')
                    or min(len(name.split()) for name in pair) < 2 or pair[0] == pair[1] or pair in seen):
                continue
            seen.add(pair)
            bouts.append((first, second, 'Amateur boxing'))
    return event, bouts


def sheet_matches(event, slug, card):
    if not event or event['state'] != card['state'] or event['date'] != card['date']:
        return False
    usa_boxing = re.fullmatch(r'boxing-(\d+)', slug)
    if usa_boxing and event['sanction']:
        return event['sanction'] == usa_boxing[1]
    return comparable(event['name']) == comparable(card['name'])


def published_sheets(today, horizon):
    _, html = fetch_source(BASE_URL, ('matchmyboxer.com',))
    soup = BeautifulSoup(html, 'html.parser')
    links = dict.fromkeys(sheet_url(tag['href']) for tag in soup.select('a[href*="/bout_sheet/"]'))
    if not any(links):
        raise ValueError('Missing public boxing bout sheet links')
    sheets = []
    for url in list(filter(None, links))[:30]:
        try:
            _, html = fetch_source(url, ('matchmyboxer.com',))
            event, _ = read_sheet(html)
        except (OSError, ValueError):
            continue
        if event and today <= event['date'] <= horizon:
            sheets.append(dict(event, url=url))
    return sheets

"""Reconstruct a pre-event record from a linked public competition history."""
from collections import Counter
from datetime import date, datetime
from http.client import HTTPException
import re

from bs4 import BeautifulSoup

from finish_results import OTHER_SPORT, PROFILE_PATHS, REGISTRY_PATH, UUID, registry_name
from monday_finish import fighter_key


DOMAINS = ('combatreg.com', 'camomma.org')
MAX_ROWS = 200
RESULTS = {'Win': 'W', 'Loss': 'L', 'Draw': 'D'}


def profile_url(fighter_id, path=None):
    """Require the event's exact link. Never construct a Registry slug from a name."""
    if not isinstance(fighter_id, str):
        return None
    if re.fullmatch('camo:' + UUID, fighter_id):
        href = '/fighters/' + fighter_id[5:]
        if not path or path == href:
            return 'https://camomma.org' + href
    if isinstance(path, str) and len(path) <= 160 and (match := PROFILE_PATHS['registry'].fullmatch(path)):
        if fighter_id == 'registry:' + match[1].lower():
            return 'https://combatreg.com' + path
    return None


def _text(node):
    return ' '.join(node.get_text(' ', strip=True).split())


def _record(counts):
    return '-'.join(str(counts[c]) for c in 'WLD')


def _registry_section(table):
    # All disciplines, including kickboxing, share the site's "mma-record" CSS.
    heading = table.find_previous('h4')
    if heading and (section := re.fullmatch(r'Official (Professional|Amateur) (MMA|Boxing) Fight Record',
                                            _text(heading))):
        return section[2].lower(), 'pro' if section[1] == 'Professional' else 'amateur'


def _registry_result(cells):
    status = cells[2].find('span')
    opponent, = cells[3].select('a[href]')
    event, = cells[5].select('a[href]')
    if (_text(cells[0]) not in ('OFF', 'SB') or not status
            or not PROFILE_PATHS['registry'].fullmatch(opponent['href'])
            or not REGISTRY_PATH.fullmatch(event['href'])
            or not _text(opponent) or not _text(event) or '*' in _text(cells[5])
            or OTHER_SPORT.search(_text(event))):
        return None
    outcomes = [RESULTS[c] for c in status.get('class', ()) if c in RESULTS]
    if outcomes == [_text(status)]:
        return outcomes[0]


def _registry(soup, sport, level, cutoff):
    table, = [t for t in soup.select('table.fighter-record') if _registry_section(t) == (sport, level)]
    rows = table.select('tbody tr')
    if not 1 <= len(rows) <= MAX_ROWS:
        return None
    counts = Counter()
    timeline = {}
    for row in rows:
        cells = row.find_all('td', recursive=False)
        if len(cells) != 9:
            return None
        day = datetime.strptime(_text(cells[1]), '%m/%d/%Y').date()
        if day in timeline:
            return None
        timeline[day] = cells
    for day, cells in sorted(timeline.items()):
        # The parenthesized figure is the record going INTO this bout. Require
        # it to reconcile at each step, even if a listing is missing in the middle.
        result = re.fullmatch(r'([WLD]) \((\d+-\d+-\d+)\)', _text(cells[2]))
        if not result or result[2] != _record(counts):
            return None
        if _registry_result(cells) != result[1]:
            return None
        if day >= cutoff:
            # Only the pre-bout figure is relevant here. Don't use a later event.
            return _record(counts) if day == cutoff else None
        counts[result[1]] += 1

    # These totals are for MMA only. A boxing profile needs a target-day
    # listing with the explicit pre-bout tally verified above.
    if sport == 'mma':
        label = 'Pro Record' if level == 'pro' else 'AM Record'
        total, = [_text(th.find_next_sibling('td')) for th in soup.select('table.fighter-info th')
                  if _text(th) == label and th.find_next_sibling('td')]
        if total == _record(counts) + ' (Win-Loss-Draw)':
            return _record(counts)


def _camo(soup, cutoff):
    # React streams some of the rows (and parts of the first row) separately.
    # Reconnect only literal segment IDs. Never evaluate the scripts.
    inserts = re.findall(r'\$RS\("(S:[a-z0-9]+)",\s*"(P:[a-z0-9]+)"\)',
                         '\n'.join(script.get_text() for script in soup.select('script')))
    if len(inserts) > MAX_ROWS * 4:
        return None
    parts = soup.select('[id^="S:"], template[id^="P:"]')
    nodes = {n['id']: n for n in parts}
    if len(nodes) != len(parts):
        return None
    for segment, placeholder in inserts:
        nodes[placeholder].replace_with(*nodes[segment].contents)
    history, = [title for title in soup.select('[data-slot="card-title"]')
                if re.fullmatch(r'Bout History \d+', _text(title))]
    card = history.find_parent(attrs={'data-slot': 'card'})
    if not card or card.select_one('template'):
        return None
    badges = card.select('span[title="Win"], span[title="Loss"], span[title="Draw"]')
    if not 1 <= len(badges) <= MAX_ROWS or len(badges) != int(_text(history).split()[-1]):
        return None
    total, prior = Counter(), Counter()
    seen = set()
    for badge in badges:
        row = badge.parent
        links = row.select('a[href^="/fighters/"]')
        opponent, = {a['href'] for a in links}
        dates = [m[1] for p in row.select('p') if (m := re.search(r' · (\d{1,2}/\d{1,2}/\d\d)$', _text(p)))]
        stamp, = dates
        day = datetime.strptime(stamp, '%m/%d/%y').date()
        result = RESULTS[badge['title']]
        if (not any(_text(a) for a in links) or not PROFILE_PATHS['camo'].fullmatch(opponent)
                or (day, opponent) in seen
                or _text(badge) != result + ' ' + badge['title']):
            return None
        seen.add((day, opponent))
        total[result] += 1
        if day < cutoff:
            prior[result] += 1
    # A paginated, incomplete or contradictory history cannot establish a record.
    stats = [_text(node) for node in soup.select('[data-slot="card-content"]')]
    for key, label in zip('WLD', ('Wins', 'Losses', 'Draws')):
        if [s for s in stats if s.endswith(' ' + label)] != [f'{total[key]} {label}']:
            return None
    if prior or any(day == cutoff for day, _ in seen):
        return _record(prior)


def _profile(fighter_id, name, before, get, path):
    url = profile_url(fighter_id, path)
    if not url or not isinstance(name, str) or len(name.split()) < 2 or not fighter_key(name):
        raise ValueError
    cutoff = date.fromisoformat(before)
    content = get(url)
    if not isinstance(content, bytes) or not 0 < len(content) <= 4 * 1024 * 1024:
        raise ValueError
    soup = BeautifulSoup(content.decode('utf-8'), 'html.parser')
    canonical, = soup.select('link[rel="canonical"][href]')
    heading, = soup.select('h1')
    identity = _text(heading) if fighter_id.startswith('camo:') else registry_name(_text(heading))
    if canonical['href'] != url or fighter_key(name) != fighter_key(identity):
        raise ValueError
    return soup, cutoff


def lookup_record(fighter_id, name, sport, level, before, get, path=None):
    """One approved profile GET at most. Return None instead of a partial record."""
    if level not in ('pro', 'amateur') or sport not in ('mma', 'boxing'):
        return None
    camo = isinstance(fighter_id, str) and fighter_id.startswith('camo:')
    if camo and (level, sport) != ('amateur', 'mma'):
        return None
    try:
        soup, cutoff = _profile(fighter_id, name, before, get, path)
        if camo:
            desc, = soup.select('meta[name="description"][content]')
            if 'CAMO amateur MMA fighter profile' not in desc['content']:
                return None
            return _camo(soup, cutoff)
        return _registry(soup, sport, level, cutoff)
    except (ValueError, TypeError, KeyError, OSError, HTTPException):
        return None


def lookup_classified(fighter_id, name, sport, before, get, path=None):
    """Require one official event-day row. Callers must also confirm the other corner."""
    if (not isinstance(fighter_id, str) or not fighter_id.startswith('registry:')
            or sport not in ('mma', 'boxing')):
        return None
    try:
        soup, cutoff = _profile(fighter_id, name, before, get, path)
        rows = soup.select('table.fighter-record tbody tr')
        if len(rows) > MAX_ROWS:
            return None
        matches = []
        for row in rows:
            cells = row.find_all('td', recursive=False)
            if len(cells) != 9:
                return None
            if datetime.strptime(_text(cells[1]), '%m/%d/%Y').date() == cutoff:
                if not _registry_result(cells):
                    return None
                matches.append(_registry_section(row.find_parent('table')))
        section, = matches
        if not section or section[0] != sport:
            return None
        # The level is still explicit when some earlier results are missing.
        return section[1], _registry(soup, sport, section[1], cutoff)
    except (ValueError, TypeError, KeyError, OSError, HTTPException):
        return None

"""Read dated bouts and reconstruct pre-event records from linked public profiles."""
from collections import Counter
from datetime import date, datetime
from http.client import HTTPException
import re

from bs4 import BeautifulSoup

from finish_results import OTHER_SPORT, PROFILE_PATHS, REGISTRY_PATH, UUID, registry_name
from monday_finish import fighter_key
from regional_polls import matchup_for


DOMAINS = ('combatreg.com', 'camomma.org')
MAX_ROWS = 200
RESULTS = {'Win': 'W', 'Loss': 'L', 'Draw': 'D'}
MMA_CLASSES = {
    'FLY': 'Flyweight', 'BW': 'Bantamweight', 'FTW': 'Featherweight', 'LW': 'Lightweight',
    'WW': 'Welterweight', 'MW': 'Middleweight', 'LHW': 'Light Heavyweight', 'HW': 'Heavyweight',
}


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


def _camo_badges(soup, *, complete):
    # React streams some of the rows (and parts of the first row) separately.
    # Reconnect only literal segment IDs. Never evaluate the scripts.
    inserts = re.findall(r'\$RS\("(S:[a-z0-9]+)",\s*"(P:[a-z0-9]+)"\)',
                         '\n'.join(script.get_text() for script in soup.select('script')))
    if len(inserts) > MAX_ROWS * 4:
        raise ValueError
    parts = soup.select('[id^="S:"], template[id^="P:"]')
    nodes = {n['id']: n for n in parts}
    if len(nodes) != len(parts):
        raise ValueError
    for segment, placeholder in inserts:
        nodes[placeholder].replace_with(*nodes[segment].contents)
    history, = [title for title in soup.select('[data-slot="card-title"]')
                if re.fullmatch(r'Bout History \d+', _text(title))]
    card = history.find_parent(attrs={'data-slot': 'card'})
    if not card or (complete and card.select_one('template')):
        raise ValueError
    badges = card.select('span[title="Win"], span[title="Loss"], span[title="Draw"]')
    if len(badges) > MAX_ROWS or (complete and (not badges or len(badges) != int(_text(history).split()[-1]))):
        raise ValueError
    return badges


def _camo_row(badge):
    row = badge.parent
    links = row.select('a[href^="/fighters/"]')
    path, = {a['href'] for a in links}
    name, = {_text(a) for a in links if _text(a)}
    stamp, = [m[1] for p in row.select('p') if (m := re.search(r' · (\d{1,2}/\d{1,2}/\d\d)$', _text(p)))]
    day = datetime.strptime(stamp, '%m/%d/%y').date()
    result = RESULTS[badge['title']]
    if (not PROFILE_PATHS['camo'].fullmatch(path) or _text(badge) != result + ' ' + badge['title']
            or row.select_one('template')):
        raise ValueError
    return day, result, name, path


def _camo(soup, cutoff):
    badges = _camo_badges(soup, complete=True)
    total, prior = Counter(), Counter()
    seen = set()
    for badge in badges:
        day, result, _, opponent = _camo_row(badge)
        if (day, opponent) in seen:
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
    # Both sources sometimes append a quoted nickname after the full name.
    plain = re.sub(r' (?:"[^"]{1,60}"|“[^”]{1,60}”)$', '', identity)
    if canonical['href'] != url or fighter_key(name) not in (fighter_key(identity), fighter_key(plain)):
        raise ValueError
    if fighter_id.startswith('camo:'):
        desc, = soup.select('meta[name="description"][content]')
        if 'CAMO amateur MMA fighter profile' not in desc['content']:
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


def _registry_fight(row, sport):
    cells = row.find_all('td', recursive=False)
    if len(cells) != 9 or not (result := _registry_result(cells)):
        return None
    day = datetime.strptime(_text(cells[1]), '%m/%d/%Y').date()
    opponent = cells[3].select_one('a[href]')
    event = cells[5].select_one('a[href]')
    if (not re.fullmatch(rf'/events/[a-z0-9_-]+:{UUID}/?', event['href'], re.I | re.ASCII)
            or not re.fullmatch(rf'{result}(?: \(\d+-\d+-\d+\))?', _text(cells[2]))
            or re.search(r'\b(no contest|exhibition|overturned|to be decided)\b', _text(cells[5]), re.I)):
        return None
    fight = dict(opponent=registry_name(_text(opponent)), opponent_path=opponent['href'],
                 result=result, url='https://combatreg.com' + event['href'])
    # The opponent column has its own pre-bout tally, independent of the
    # profile owner's tally and of the current record at the top of the page.
    record = re.fullmatch(re.escape(_text(opponent)) + r' \((\d+-\d+-\d+)\)', _text(cells[3]))
    if record:
        fight['opponent_record'] = record[1]
    if sport == 'mma' and (weight := MMA_CLASSES.get(next(cells[4].stripped_strings, None))):
        fight['weight_class'] = weight
    return day, fight


def _camo_fight(badge, url):
    day, result, name, path = _camo_row(badge)
    lines = [_text(p) for p in badge.parent.select('p')]
    if any(OTHER_SPORT.search(line) or re.search(r'\b(no contest|exhibition|boxing)\b', line, re.I)
           for line in lines):
        return None
    fight = dict(opponent=name, opponent_path=path, result=result, url=url)
    weights = {m[1] for line in lines if (m := re.search(r' · (\d{2,3}(?:\.\d+)? lbs?)$', line))}
    if len(weights) == 1:
        fight['weight_class'] = weights.pop()
    return day, fight


def lookup_history(fighter_id, name, sport, level, before, get, path=None):
    """Read independently verifiable prior bouts, even when the full record has gaps."""
    if level not in ('pro', 'amateur') or sport not in ('mma', 'boxing'):
        return None
    url = profile_url(fighter_id, path)
    if not url:
        return None
    source = fighter_id.split(':', 1)[0]
    if source == 'camo' and (sport, level) != ('mma', 'amateur'):
        return None
    try:
        soup, cutoff = _profile(fighter_id, name, before, get, path)
        if source == 'camo':
            rows = _camo_badges(soup, complete=False)
        else:
            table, = [t for t in soup.select('table.fighter-record') if _registry_section(t) == (sport, level)]
            rows = table.select('tbody tr')
            if len(rows) > MAX_ROWS:
                return None
    except (ValueError, TypeError, KeyError, OSError, HTTPException):
        return None

    fights = {}
    for row in rows:
        try:
            parsed = _camo_fight(row, url) if source == 'camo' else _registry_fight(row, sport)
        except (ValueError, TypeError, KeyError):
            continue
        if not parsed:
            continue
        day, fight = parsed
        opponent = fight['opponent']
        if (day >= cutoff or len(opponent.split()) < 2 or not matchup_for(name, opponent)
                or fighter_key(name) == fighter_key(opponent)):
            continue
        href = fight['opponent_path']
        opponent_id = source + ':' + PROFILE_PATHS[source].fullmatch(href)[1].lower()
        if opponent_id == fighter_id or not profile_url(opponent_id, href):
            continue
        fight.update(date=day.isoformat(), opponent_id=opponent_id, sport=sport, level=level)
        # A repeated row is one result. Disagreeing entries cannot establish it.
        key = (day, opponent_id)
        if fights.setdefault(key, fight) != fight:
            fights[key] = None
    return [fight for _, fight in sorted(fights.items()) if fight]

"""Read earlier results for an already verified Tapology fighter link."""

from collections import Counter
from datetime import date, datetime
from http.client import HTTPException
import re

from bs4 import BeautifulSoup

from nationwide_store import STATES


SITE = 'https://www.tapology.com'
PROFILE = re.compile(r'https://www\.tapology\.com/fightcenter/fighters/[a-z0-9][a-z0-9-]{0,158}')
OPPONENT = re.compile(r'/fightcenter/fighters/([1-9][0-9]{0,11})(?:-[a-z0-9-]+)?')
OUTCOMES = {'win': 'W', 'loss': 'L', 'draw': 'D'}
LEVELS = {'professional bouts': 'pro', 'amateur bouts': 'amateur'}
STATE_CODES = {name: code for code, name in STATES.items()}
WEIGHT = re.compile(r'\bWeight:\s*(?:([A-Za-z -]+weight)\s*·\s*)?(\d{2,3}(?:\.\d+)?) lbs\b')
NON_RESULT = re.compile(r'\b(?:cancelled|exhibition|no contest|overturned|upcoming|scheduled)\b', re.I)


def _text(node):
    return ' '.join(node.get_text(' ', strip=True).split()) if node else ''


def _verified_profile(soup, url, name):
    canonical = [tag.get('href') for tag in soup.find_all('link', rel='canonical')]
    if canonical != [url] or len(soup.find_all('title')) != 1:
        return False
    # Page titles append an optional quoted nickname. Short and full names
    # must be resolved by the original event link, never guessed by this reader.
    title = re.fullmatch(r'([^|]+?)(?: \("[^"]+"\))? \| (?:Boxer|(?:MMA )?Fighter) Page \| Tapology',
                         _text(soup.title))
    return bool(title and title[1].casefold() == ' '.join(name.split()).casefold())


def _single_level(soup, rows, sport):
    # Single-group profiles omit a section heading. Require the explicit
    # sport/level record to cover every listed result. Some older bouts may
    # be absent, so we never infer additional bouts from that total.
    label = 'MMA' if sport == 'mma' else 'Boxing'
    records = soup.find_all('strong', string=re.compile(rf'^(Pro|Amateur) {label} Record:$'))
    if len(records) != 1:
        return None
    record = records[0]
    total = re.search(r'\b(\d+)-(\d+)-(\d+)\s*\(Win-Loss-Draw\)', _text(record.parent))
    counts = Counter(row.get('data-status') for row in rows
                     if row.get('data-sport') == sport and not NON_RESULT.search(_text(row)))
    if total and all(counts[key] <= int(count) for key, count in zip(OUTCOMES, total.groups())):
        return 'pro' if _text(record).startswith('Pro') else 'amateur'


def _date_and_source(row, url, bid):
    # Older verified regional rows sometimes link only the promotion. Link
    # directly to that row's fragment on the fighter profile in this case.
    link = row.find('a', href=re.compile(rf'^/fightcenter/bouts/{bid}-[a-z0-9-]+$'))
    if _text(link):
        source = SITE + link['href']
        anchors = row.find_all('a', href=re.compile(r'^/fightcenter/events/[a-z0-9-]+$'))
    elif (row.get('id') == 'b' + bid and row.find('a', title='Promotion Page')
          and not row.find('a', href=re.compile('^/fightcenter/bouts/'))):
        source = url + '#b' + bid
        anchors = row.find_all('a', href='javascript:void(0)')
    else:
        return None, None
    days = {_text(a) for a in anchors if re.fullmatch(r'[0-9]{4} [A-Z][a-z]{2} [0-9]{1,2}', _text(a))}
    if len(days) == 1:
        try:
            return datetime.strptime(days.pop(), '%Y %b %d').date(), source
        except ValueError:
            pass
    return None, None


def _details(row, bout):
    record = _text(row.find(title='Opponent Record Before Fight'))
    if re.fullmatch(r'[0-9]+-[0-9]+(?:-[0-9]+)?', record):
        bout['opponent_record'] = record if record.count('-') == 2 else record + '-0'
    location = row.find(class_='displayLocation')
    if location and location.find('img', src=re.compile('^/assets/flags/US-')):
        state = STATE_CODES.get(_text(location.find('span')).rpartition(', ')[2])
        if state:
            bout['state'] = state
    # Do not mistake the subsequent weigh-in figure for the contracted limit.
    if weight := WEIGHT.search(_text(row.find(class_='details'))):
        division, pounds = weight.groups()
        bout['weight_class'] = division if division and division != 'Catchweight' else pounds + ' lbs'


def _bout(row, sport, level, cutoff, url, bid):
    result = OUTCOMES.get(row.get('data-status'))
    marker = _text(row.find(class_='record-result-rail')).split()
    if not result or not marker or marker[0] != result or NON_RESULT.search(_text(row)):
        return None
    day, source = _date_and_source(row, url, bid)
    if not day or day >= cutoff:
        return None
    links = row.find_all('a', href=re.compile('^/fightcenter/fighters/'))
    if len(links) != 1 or not (opponent := OPPONENT.fullmatch(links[0]['href'])):
        return None
    name = _text(links[0])
    if (len(name.split()) < 2 or re.search(r'\b(?:unknown|tbd|opponent|TBA)\b|\b[A-Z]\.', name, re.I)
            or url.rsplit('/', 1)[1].split('-')[0] == opponent[1]):
        return None
    bout = {'date': day.isoformat(), 'opponent': name, 'opponent_id': 'tapology:' + opponent[1],
            'result': result, 'sport': sport, 'level': level, 'url': source}
    _details(row, bout)
    return bout


def lookup_tapology(url, name, sport, level, before, get):
    """Return dated appearances before the cutoff, or None for an unverified source."""
    if (not isinstance(url, str) or not PROFILE.fullmatch(url)
            or not isinstance(name, str) or len(name.split()) < 2
            or sport not in ('mma', 'boxing') or level not in ('pro', 'amateur')):
        return None
    try:
        cutoff = date.fromisoformat(before) if isinstance(before, str) else before
        if type(cutoff) is not date:
            return None
        content = get(url)
        if not isinstance(content, bytes):
            return None
        soup = BeautifulSoup(content.decode('utf-8'), 'html.parser')
    except (HTTPException, OSError, ValueError):
        return None
    sections = soup.select('#fighterRecord .fighterFightResults')
    if len(sections) != 1 or not _verified_profile(soup, url, name):
        return None
    section = sections[0]
    rows = section.find_all(class_='fighter-record-bout')
    if not 1 <= len(rows) <= 500:
        return None
    if section.find('header'):
        rows = [row for row in rows
                if LEVELS.get(_text(row.parent.find_previous_sibling('header')).lower()) == level]
    elif _single_level(soup, rows, sport) != level:
        return None
    found = {}
    for row in rows:
        bid = row.get('data-bout-id', '')
        if row.get('data-sport') != sport or not re.fullmatch('[1-9][0-9]{0,11}', bid):
            continue
        bout = _bout(row, sport, level, cutoff, url, bid)
        if bid in found and found[bid] != bout:
            return None
        found[bid] = bout
    return sorted((item for item in found.values() if item), key=lambda item: item['date'])

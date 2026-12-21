"""Legacy Fighting Alliance's official U.S. main card and preliminary results."""
from datetime import datetime
import re

from bs4 import BeautifulSoup

from nationwide_store import STATES
from regional_polls import matchup_for


DOMAINS = ('www.lfa.com',)
INDEX = 'https://www.lfa.com/news/'
POST = re.compile(r'https://www\.lfa\.com/([a-z0-9-]{1,180})/')
DATELINE = re.compile(
    r"(?:FOR IMMEDIATE RELEASE )?([A-Z][A-Z .’'-]{1,60}), ([A-Z ]+) "
    r"\(([A-Z]+ \d{1,2}, \d{4})\) [—–-] Legacy Fighting Alliance\b", re.I)
NUMBERS = ('zero one two three four five six seven eight nine ten eleven twelve thirteen '
           'fourteen fifteen sixteen seventeen eighteen nineteen twenty').split()
RESULT = re.compile(r"([\w .’'()-]+): ([\w .’'-]+?) (?:defeats|def\.) ([\w .’'-]+?) (?:via|by) (.+)", re.I)
NO_CONTEST = re.compile(r"([\w .’'()-]+): ([\w .’'-]+?) vs\.? ([\w .’'-]+?) "
                        r"(?:declared|ruled) (?:a )?no contest\.?", re.I)
PENDING = re.compile(r"([\w .’'()-]+): ([\w .’'-]+?) vs\.? ([\w .’'-]+?) "
                     r"(?:[–—-] )?result pending\.?", re.I)
DECISION = re.compile(r'((?:split|unanimous|majority) decision)(?: \(\d+-\d+(?:, \d+-\d+){2}\))?', re.I)
DIVISION = re.compile(r'\b(?:(?:light|super|junior) )?(?:atom|straw|fly|bantam|feather|light|welter|'
                      r'middle|heavy|catch)weight\b', re.I)
STOP = re.compile(r"(KO/TKO|KO|TKO|(?:technical )?submission)( \([\w .’'/-]{1,70}\))?(.+)", re.I)
CLOCK = r'((?!0:00)[0-4]:[0-5]\d|5:00)'
ROUND_FIRST = re.compile(r'(?:, R| [—–-] Round )([1-5]),? ' + CLOCK, re.I)
TIME_FIRST = re.compile(' at ' + CLOCK + r' of Round ([1-5])', re.I)


def _text(node):
    return ' '.join(node.get_text(' ', strip=True).split())


def _dateline(text):
    """Use the location and day from the release itself, never its posting date."""
    match = DATELINE.match(text)
    if not match:
        return None
    city, state, raw_day = match.groups()
    code = next((key for key, name in STATES.items() if name.casefold() == state.casefold()), None)
    if not code or city.casefold() in ('tba', 'tbd', 'unknown'):
        return None
    try:
        return datetime.strptime(raw_day, '%B %d, %Y').date(), city.title(), code
    except ValueError:
        return None


def _event_number(url, title):
    post = POST.fullmatch(url)
    numbers = re.findall(r'\bLFA (\d{1,4})\b', title, re.I)
    if post and len(numbers) == 1 and re.findall(r'\blfa-(\d+)\b', post[1]) == numbers:
        return numbers[0]


def discover(start, end, get):
    """The weekly news index includes press-release excerpts alongside previews."""
    soup = BeautifulSoup(get(INDEX) or b'', 'html.parser')
    if not soup.select_one('article h2.entry-title a[href]') or not soup.select_one('article .entry-content'):
        raise ValueError('Unrecognized LFA news index')
    seen = set()
    for article in soup.select('article'):
        link = article.select_one('h2.entry-title a[href]')
        excerpt = article.select_one('.entry-content')
        if not link or not excerpt or not _event_number(link['href'], _text(link)):
            continue
        info = _dateline(_text(excerpt))
        if info and start <= info[0] <= end and link['href'] not in seen:
            seen.add(link['href'])
            yield info[0].isoformat(), link['href']


def _bout(line):
    match = RESULT.fullmatch(line) or NO_CONTEST.fullmatch(line) or PENDING.fullmatch(line)
    if not match:
        return None
    division, winner, loser = match.group(1, 2, 3)
    if (not re.search(r'\b\w*weight\b', division, re.I) or
            re.search(r'boxing|grappling|jiu.jitsu|BJJ|muay thai|karate', division, re.I) or
            min(len(n.split()) for n in (winner, loser)) < 2 or not matchup_for(winner, loser)):
        return None
    if match.re is PENDING:
        if (not DIVISION.fullmatch(re.sub(r'(?: Bout)?(?: \(\d{2,3} lbs?\))?$', '', division, flags=re.I))
                or not all(re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .’'-]){1,70}", n) for n in (winner, loser))
                or re.search(r'\b(?:defeats?|def|by|via|winner|disputed|under review|vs|overturned|cancelled|'
                             r'canceled|no contest|draw|KO|TKO|decision|submission)\b', winner + ' ' + loser, re.I)):
            return None
        return winner, loser
    details = {}
    classes = {name.title() for name in DIVISION.findall(division)}
    if len(classes) == 1:
        details['weight_class'] = classes.pop()
    levels = {'amateur' if tag in ('amateur', 'am') else 'pro'
              for tag in re.findall(r'\b(?:amateur|am|pro|professional)\b', division.lower())}
    if len(levels) == 1:
        details['level'] = levels.pop()
    if match.re is NO_CONTEST:
        # Retain both names so the ruling can displace an earlier reported win.
        # The weekly scorer excludes these pairs before scoring or writing copy.
        return dict(winner=winner, loser=loser, method='No contest', round=None, time='', sport='mma', **details)
    outcome = match[4]
    number, clock = None, ''
    if decision := DECISION.fullmatch(outcome):
        method = decision[1].lower()
        # The release lists the winner first. Retain the dissenting judge's order.
        scores = [[int(a), int(b)] for a, b in re.findall(r'\b(\d{1,2})-(\d{1,2})\b', outcome)]
        if len(scores) == 3 and all(0 < score <= 50 for card in scores for score in card):
            votes = (sum(a > b for a, b in scores), sum(a == b for a, b in scores))
            if votes == {'split': (2, 0), 'majority': (2, 1), 'unanimous': (3, 0)}[method.split()[0]]:
                details['scores'] = scores
    elif stop := STOP.fullmatch(outcome):
        kind, detail, stamp = stop.groups()
        method = (kind.capitalize() if 'submission' in kind.lower() else kind.upper()) + (detail or '')
        if result := TIME_FIRST.fullmatch(stamp):
            clock, number = result.groups()
        elif result := ROUND_FIRST.fullmatch(stamp):
            number, clock = result.groups()
        else:
            return None
        number = int(number)
    else:
        return None
    return dict(winner=winner, loser=loser, method=method, round=number, time=clock, sport='mma', **details)


def _recap(day, url, content):
    """Identify the official recap independently of whether all outcomes are still readable."""
    soup = BeautifulSoup(content or b'', 'html.parser')
    canonical = soup.select('link[rel="canonical"]')
    titles = soup.select('article h1.entry-title')
    bodies = soup.select('article .entry-content')
    if (len(canonical) != 1 or canonical[0].get('href') != url or
            len(titles) != 1 or len(bodies) != 1):
        return None
    number = _event_number(url, _text(titles[0]))
    info = _dateline(_text(bodies[0]))
    if not number or not info or info[0].isoformat() != day:
        return None
    blocks = [el for el in bodies[0].find_all(recursive=False) if _text(el)]
    headers = [i for i, el in enumerate(blocks) if re.fullmatch(
        rf'Official LFA {number} Results|LFA {number}: .+ Official Results', _text(el), re.I)]
    if len(headers) != 1:
        return None
    start = headers[0]
    intro = ' '.join(_text(el) for el in blocks[:start])
    if not re.search(rf'\bLFA {number}\b', intro, re.I):
        return None
    return number, info, intro, bodies[0], blocks[start + 1:start + 5]


def same_recap(day, url, content, previous):
    """Only a newly verified copy of the same release can displace cached results."""
    recap = _recap(day, url, content)
    if not recap:
        return False
    number, (_, city, state), *_ = recap
    return (previous['date'] == day and previous['event'] == f'LFA {number}'
            and previous['city'] == city and previous['state'] == state)


def read_sheet(day, url, content):
    """Only a named, explicitly pending pair can be counted without a verdict."""
    recap = _recap(day, url, content)
    if not recap:
        return None
    number, info, intro, body, sections = recap
    if (len(sections) != 4 or _text(sections[0]).lower() != 'main card' or
            _text(sections[2]).lower() != 'preliminary card' or
            body.select('ul, ol') != sections[1::2]):
        return None
    bouts = []
    fighters = set()
    for group in sections[1::2]:
        rows = group.find_all(recursive=False)
        if not rows:
            return None
        for row in rows:
            bout = _bout(_text(row)) if row.name == 'li' else None
            if not bout:
                return None
            pending = isinstance(bout, tuple)
            names = {name.casefold() for name in (bout if pending else (bout['winner'], bout['loser']))}
            if len(names) != 2 or names & fighters:
                return None
            fighters.update(names)
            if not pending:
                bouts.append(bout)
    listed = len(fighters) // 2
    counts = re.findall(r'\b(\w+)-bout (?:fight )?card\b', intro.lower())
    expected = {str(listed)}
    if listed < len(NUMBERS):
        expected.add(NUMBERS[listed])
    if not bouts or not set(counts) <= expected:
        return None
    sheet = dict(slug='', state=info[2], date=day, city=info[1], event=f'LFA {number}',
                 source='Legacy Fighting Alliance', promoter='Legacy Fighting Alliance', url=url,
                 extra=[], complete=len(bouts) == listed, bouts=bouts)
    if not sheet['complete']:
        sheet['listed_count'] = listed
    return sheet

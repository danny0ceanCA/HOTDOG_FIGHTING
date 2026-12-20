"""Read Fight Club OC's own post-show reports. Skip recaps we cannot score in full."""
from datetime import date, timedelta
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from regional_polls import matchup_for


DOMAINS = ('socafights.com',)
INDEX = 'https://socafights.com/news/'
POST = re.compile(r'https://socafights\.com/[a-z0-9-]{1,180}/')
LAG = timedelta(days=7)
VENUE_DATE = re.compile(
    r'\bHangar at the OC Fair & Events? Center in Costa Mesa, (?:CA|California) on '
    r'([a-z]+) (\d{1,2})(?:st|nd|rd|th)?\b', re.I)
MONTHS = 'January February March April May June July August September October November December'.split()
NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
ORDINALS = 'zero first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth'.split()
COUNT = re.compile(r'\b(\d{1,2}|' + '|'.join(NUMBERS) + r')[ -](?:\w+ ){0,3}(?:bouts|contests|fights)\b')


def _publication(node):
    try:
        return date.fromisoformat(node['datetime'][:10]) if node else None
    except (ValueError, KeyError, TypeError):
        return None


def discover(start, end, get):
    """Return publication days. The recap's opening paragraph supplies the fight date."""
    page = INDEX
    seen = set()
    for number in range(2, 8):
        soup = BeautifulSoup(get(page) or b'', 'html.parser')
        dates = []
        for link in soup.select('a.post-card-link[href]'):
            published = _publication(link.select_one('time[datetime]'))
            if not published:
                continue
            dates.append(published)
            try:
                url = urljoin(page, link['href'])
            except ValueError:
                continue
            if start <= published <= end + LAG and POST.fullmatch(url) and url not in seen:
                seen.add(url)
                yield published.isoformat(), url
        following = soup.select_one('a.next.page-numbers[href]')
        if not following or not dates or min(dates) < start:
            break
        page = f'{INDEX}page/{number}/'
        if following['href'] != page:
            break


def _fight_day(lead, published):
    matches = VENUE_DATE.findall(lead)
    if len(matches) != 1 or not re.search(r'\bFight Club OC\b', lead, re.I):
        return None
    month, day = matches[0]
    # A December show might be written up in early January.
    for lag in range(LAG.days + 1):
        actual = published - timedelta(days=lag)
        if (month.title() == MONTHS[actual.month - 1] and int(day) == actual.day
                and all(int(y) == actual.year for y in re.findall(r'\b20\d\d\b', lead))):
            return actual.isoformat()


# SOCA prints each fighter's W-L[-D] after their name. Do not use records to infer winners.
NAME = r"[A-ZÀ-Þ][a-zA-ZÀ-ÿ'’-]{1,36}"
FIGHTER = re.compile(rf"\b({NAME}(?: {NAME}){{1,3}}) \(?\d{{1,3}}-\d{{1,3}}(?:-\d+)?\b")
ROUND = re.compile(r'\b(?:at (\d:\d\d) )?(?:in|of) (?:the )?(' + '|'.join(ORDINALS[1:]) + r') round\b', re.I)
DIVISION = re.compile(r'\b((?:(?:light|super|junior) )?(?:atom|straw|fly|bantam|feather|light|welter|'
                      r'middle|cruiser|heavy|catch)weight) (?:division|contest|bout|fight|match)\b', re.I)


def _sport(text):
    # In mixed reports the promoter also identifies boxers by their six- or four-round
    # assignments and knockout records. Three rounds alone cannot establish MMA.
    if re.search(r'\b(?:kickboxing|muay thai|grappling|exhibition|bare.knuckle)\b', text, re.I):
        return None
    explicit = re.sub(r'\([^()]*\)', '', text)
    mma = re.search(r'\bMMA\b', explicit)
    boxing = re.search(r'\bboxing\b', explicit, re.I) or (
        re.search(r'\b(?:4|6|8|10|12)[ -]round\b', text) and re.search(r'\d+ ?KOs?\b', text))
    if bool(mma) != bool(boxing):
        return 'mma' if mma else 'boxing'


def _finishes(text, surname, opponent):
    """Keep the result clause so only the clock attached to that action can count."""
    name, other = (rf'\b{re.escape(s)}\b' for s in (surname, opponent))
    # The Dec 10 recap spells the full name Chavez, then uses Chaves in the action.
    # Allow that spelling only in the object position, never to identify the winner.
    victim = re.sub(r'ez\\b$', r'e[zs]\\b', other)
    active = name + r' (?:jumped on (?:him|her) and )?dropped ' + victim
    passive = other + r' (?:was|got) dropped by ' + name
    counted = r'(?: again)? and (?:at that point )?the (?:ref|referee) counted (?:him|her) out\b'
    # "Stopped Jones' jab" and "stopped Jones from advancing" describe exchanges.
    terminal = r'(?=$|[.,!?]| (?:at \d|in (?:the )?\w+ round\b))'
    patterns = (
        ('KO', other + r' went down for the count\b'),
        ('KO', rf'(?:{active}|{passive})' + counted),
        ('KO/TKO', name + r' (?:knocked out|stopped) ' + other + terminal),
        ('KO/TKO', name + r' finished (?:him|her) off\b'),
        ('Submission', name + r' (?:was able to submit|submitted) ' + other),
        ('TKO', name + r' overtook [^.?!]{0,80}referee [^.?!]{0,70}bout was stopped'),
    )
    for method, pattern in patterns:
        for match in re.finditer(pattern, text):
            yield method, match


def _stamp(text, match):
    """Accept 'In the second round Smith ...' and 'Smith ... at 1:28 of the second round'."""
    prefix = re.split(r'(?<=[.!?]) ', text[:match.start()])[-1].rstrip(' ,')
    suffix = text[match.end():].lstrip(' ,')
    suffix = re.sub(r'^(?:via a (?:\w+ ){0,3}choke|and a series of shots to end matters) ', '', suffix)
    after = ROUND.match(suffix)
    before = ROUND.fullmatch(prefix)
    if bool(before) != bool(after):
        return (before or after).groups(default='')


def _decisions(text, surname, opponent):
    name, other = (rf'\b{re.escape(s)}\b' for s in (surname, opponent))
    for decision in re.finditer(
        name + r' (?:was (?:awarded|rewarded for [^.?!]{1,40} with)|won by|earned|took it to earn|'
        r'took the \w+ and was awarded) (?:a |the )?(?:(unanimous|split|majority) )?decision\b', text):
        yield decision[1].capitalize() + ' decision' if decision[1] else 'Decision'
    if re.search(r'taking a (?:\w+ )?decision over (?:' + NAME + r' ){0,3}' + other, text):
        yield 'Decision'


def _bout(text):
    if re.search(r'\b(?:scheduled|cancelled|canceled|pending|overturned|preview|prediction|no contest)\b', text, re.I):
        return None
    # City possessives (e.g. "Santa Ana’s") are not part of a name.
    fighters = FIGHTER.findall(re.sub(r"\b\w+['’]s ", 'from ', text))
    sport = _sport(text)
    if (len(fighters) != 2 or not sport or not matchup_for(*fighters)
            or any(re.search(r'\b(?:\w*weight|Marine|MMA|TBD)\b', name, re.I) for name in fighters)):
        return None
    surnames = [name.split()[-1] for name in fighters]
    if surnames[0].casefold() == surnames[1].casefold():
        return None
    finishes = [(i, method, match) for i in (0, 1)
                for method, match in _finishes(text, surnames[i], surnames[1 - i])]
    results = {(i, method) for i, method, _ in finishes}
    results.update((i, method) for i in (0, 1) for method in _decisions(text, surnames[i], surnames[1 - i]))
    if re.search(r'\b(?:ended up being|was declared|ended in) a draw\b', text):
        results.add((0, 'Draw'))
    if len(results) != 1:
        return None
    winner, method = results.pop()
    if method == 'Submission' and sport != 'mma':
        return None
    if method == 'KO/TKO' and sport == 'mma' and not re.search(r'\b(?:knocked out|strikes|punches)\b', text):
        return None
    # Most recaps have no official clock. Don't substitute the scheduled distance or
    # match a time from an earlier exchange.
    number, clock = None, ''
    if len(finishes) == 1 and (stamp := _stamp(text, finishes[0][2])):
        clock, ordinal = stamp
        number = ORDINALS.index(ordinal.lower())
        limit = '5:00' if sport == 'mma' else '3:00'
        if (sport == 'mma' and number > 5) or (clock and (clock > limit or int(clock[-2:]) > 59)):
            return None
    bout = dict(winner=fighters[winner], loser=fighters[1 - winner], sport=sport,
                method=method, round=number, time=clock)
    classes = {name.title() for name in DIVISION.findall(text)}
    if len(classes) == 1:
        bout['weight_class'] = classes.pop()
    levels = set(re.findall(r'\b(amateur|pro)(?:fessional)? (?:mma |boxing )?(?:contest|bout|fight|match)\b',
                            text.lower()))
    if re.search(r'\bmaking (?:his|her) pro(?:fessional)? debut\b', text, re.I):
        levels.add('pro')
    if len(levels) == 1:
        bout['level'] = levels.pop()
    return bout


def recap(day, url, content):
    """Identify the published Fight Club OC recap before interpreting outcomes."""
    if not POST.fullmatch(url) or not content:
        return None
    soup = BeautifulSoup(content, 'html.parser', from_encoding='utf-8')
    canonical = soup.select('meta[property="og:url"]')
    stamps = soup.select('.single-post-hero-meta time[datetime]')
    bodies = soup.select('article .post-content')
    if len(canonical) != 1 or canonical[0].get('content') != url or len(stamps) != 1 or len(bodies) != 1:
        return None
    published = _publication(stamps[0])
    if not published or published.isoformat() != day:
        return None
    paragraphs = [' '.join(p.get_text(' ', strip=True).split()) for p in bodies[0].find_all(recursive=False)
                  if p.get_text(strip=True)]
    if len(paragraphs) < 4:
        return None
    actual = _fight_day(paragraphs[0], published)
    if not actual or not re.match(r'(?:Starting|Opening) the (?:evening|show|proceedings)\b', paragraphs[1]):
        return None
    return actual, paragraphs


def read_sheet(day, url, content):
    article = recap(day, url, content)
    if not article:
        return None
    actual, paragraphs = article
    # Keep the entire run from opener through closer. Never silently drop an unreadable
    # undercard paragraph or count an upcoming fight in the ticket announcement.
    while re.match(r'^(?:Visit FightClubOC\.com|Fight Club(?: OC)? (?:returns|is ))', paragraphs[-1]):
        if FIGHTER.search(paragraphs[-1]):
            return None
        paragraphs.pop()
    rows = paragraphs[1:]
    if len(rows) < 3 or not re.search(
            r"^(?:Closing out the night|Lastly,|This night[’']s .*Young Champions bout|In the main event)", rows[-1]):
        return None
    count = COUNT.search(paragraphs[0].lower())
    if count and count[1] not in (str(len(rows)), NUMBERS[len(rows)] if len(rows) < len(NUMBERS) else ''):
        return None
    bouts = [_bout(text) for text in rows]
    if not all(bouts) or len({b[key].casefold() for b in bouts for key in ('winner', 'loser')}) != 2 * len(rows):
        return None
    return dict(slug='', state='ca', date=actual, event='Fight Club OC', city='Costa Mesa',
                source='SOCA Fights', promoter='SOCA Fights', url=url, complete=True, bouts=bouts, extra=[])

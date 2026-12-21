"""Pennsylvania State Athletic Commission result sheets for The Monday Finish."""
from datetime import datetime
from io import BytesIO
import re
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from regional_polls import matchup_for


DOMAINS = ('www.pa.gov',)
INDEX = 'https://www.pa.gov/agencies/dos/programs/state-athletic/results'
DIRECTORY = '/content/dam/copapwp-pagov/en/dos/programs/state-athletics/results/'
LISTING = re.compile(r"([A-Za-z]+)\.? (\d{1,2}), (20\d\d) - (MMA|Boxing) - (.+) - ([\w .’'-]+), PA")
METHODS = {'SPL': 'Split decision', 'MAJ': 'Majority decision', 'UNA': 'Unanimous decision',
           'KO': 'KO', 'TKO': 'TKO', 'SUB': 'Submission', 'TAP': 'Submission',
           'DRW': 'Draw', 'DQ': 'Disqualification', 'NC': 'No contest'}
ROW = re.compile(r'(?:(\d{1,2}) )?([^\d,]+, [^\d,]+) (W|L|DRAW|NC) ([A-Z]+) (\d{1,2})RD')
PENDING = re.compile(r'([1-5] )?([^\d,]+, [^\d,]+) PENDING')
HOLDS = {'guillotine': 'guillotine choke', 'rear naked': 'rear-naked choke',
         'rnc': 'rear-naked choke', 'arm triangle': 'arm triangle', 'arm bar': 'armbar',
         'armbar': 'armbar', 'anaconda': 'anaconda choke'}


def _approved(day, url):
    parsed = urlsplit(url)
    path = unquote(parsed.path)
    prefix = DIRECTORY + day[:4] + '/'
    return (parsed.scheme == 'https' and parsed.netloc in DOMAINS and not parsed.query and not parsed.fragment
            and path.startswith(prefix) and re.fullmatch(r'[^/\\?#\x00-\x1f]+\.pdf', path[len(prefix):], re.I))


def discover(start, end, get):
    """Keep the commission label with the link. PDFs omit city and some filenames mislabel the sport."""
    listings = {}
    links = BeautifulSoup(get(INDEX) or b'', 'html.parser').select('a[href]')
    if not any(DIRECTORY in a['href'] for a in links):
        raise ValueError('Unrecognized Pennsylvania results index')
    for a in links:
        label = ' '.join(a.get_text(' ', strip=True).split())
        match = LISTING.fullmatch(label)
        if not match:
            continue
        month, number, year, sport, venue, city = match.groups()
        try:
            fmt = '%b' if len(month) == 3 else '%B'
            day = datetime.strptime(f'{month} {number} {year}', fmt + ' %d %Y').date()
            url = urljoin(INDEX, a['href'])
            if not start <= day <= end or not _approved(day.isoformat(), url):
                continue
        except ValueError:
            continue
        if re.search(r'\b(?:kick ?boxing|muay thai|bare.knuckle|bkfc)\b', venue, re.I):
            continue
        row = (day.isoformat(), url, dict(venue=venue, city=city, sport=sport.lower()))
        if listings.setdefault(url, row) != row:
            listings[url] = None
    yield from filter(None, listings.values())


def _key(value):
    return ' '.join(re.findall(r'\w+', value.casefold()))


def _page(text, day, meta):
    # Layout extraction keeps wrapped names, results and remarks in separate columns.
    lines = text.splitlines()
    table, = (i for i, line in enumerate(lines)
              if ' '.join(line.split()) == 'Rounds Contestants Result State Weight Birth Date Fed Id Remarks')
    header = '\n'.join(lines[:table])
    if 'PENNSYLVANIA DEPARTMENT OF STATE' not in header or 'STATE ATHLETIC COMMISSION' not in header:
        raise ValueError
    if re.search(r'\b(?:KICK ?BOXING|MUAY THAI|BARE.KNUCKLE|MIXED SPORTS)\b', header, re.I):
        raise ValueError
    dates = re.findall(r'\bDate:\s*(\d+/\d+/\d+)', header)
    locations = re.findall(r'Location:[ ]+(.+?)(?:[ ]{2,}|$)', header, re.M)
    events = re.findall(r'Event:[ ]+(.+?)(?:[ ]{2,}|$)', header, re.M)
    if len(dates) != 1 or datetime.strptime(dates[0], '%m/%d/%Y').date().isoformat() != day:
        raise ValueError
    venue = meta['venue']
    if len(locations) != 1 or _key(locations[0]) not in (_key(venue), _key(venue + ' ' + meta['city'])):
        raise ValueError
    if meta['sport'] == 'mma':
        if events != ['MIXED MARTIAL ARTS'] and not (
                events == ['MIXED MARTIAL'] and re.search(r'(?m)^\s*ARTS\b', header)):
            raise ValueError
    elif meta['sport'] != 'boxing' or events != ['BOXING']:
        raise ValueError

    # Column headings are centered. Discard all personal and licensing fields.
    stop = lines[table].index('State') - 4
    remarks = lines[table].index('Remarks') - 3
    rows = []
    for line in lines[table + 1:]:
        left = ' '.join(line[:stop].upper().split())
        if ',' in left:
            rows.append([left, ''])
        elif left:
            if not rows:
                raise ValueError
            if re.fullmatch(r'\d{1,2}RD', left):
                rows[-1][0] += ' ' + left
            elif re.fullmatch(r"[A-ZÀ-ÖØ-Þ .’'-]+", left) and re.search(r', [WL] ', rows[-1][0]):
                # The first name may wrap beneath a long, hyphenated surname.
                rows[-1][0] = rows[-1][0].replace(',', ', ' + left, 1)
            else:
                raise ValueError
        if rows:
            rows[-1][1] += ' ' + line[remarks:]
    if not rows or len(rows) % 2:
        raise ValueError
    for i in range(0, len(rows), 2):
        yield _bout(rows[i:i + 2], meta['sport'])


def _name(value):
    last, first = value.split(', ')
    if not all(re.fullmatch(r"[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ .’'-]*", part)
               and part not in ('TBA', 'TBD', 'UNKNOWN', 'PENDING') for part in (first, last)):
        raise ValueError
    return f'{first} {last}'.title()


def _clock(notes, sport, number):
    # Some reports record ":48" or "48 Sec". A bare number could be a suspension.
    times = {f'{int(m or 0)}:{s}' for m, s in re.findall(r'(\d*):(\d+)\b', notes)}
    for seconds in re.findall(r'(?<![:\d])(\d{1,2})\s*sec(?:onds?)?\b', notes):
        times.add(f'0:{int(seconds):02}')
    rounds = re.findall(r'\b(?:rd|round)\s*-?\s*(\d+)\b', notes)
    if len(times) > 1 or any(int(r) != number for r in rounds):
        raise ValueError
    if not times:
        return ''
    clock = times.pop()
    if (not re.fullmatch(r'\d:[0-5]\d', clock) or clock == '0:00'
            or clock > ('5:00' if sport == 'mma' else '3:00')):
        raise ValueError
    return clock


def _bout(pair, sport):
    if sport == 'mma' and all(row.endswith(' PENDING') and not notes.strip() for row, notes in pair):
        first, second = (PENDING.fullmatch(row) for row, _ in pair)
        if not first or not second or not first[1] or second[1]:
            raise ValueError
        names = (_name(first[2]), _name(second[2]))
        if (not matchup_for(*names) or
                any(re.search(r'\b(?:W|L|DRAW|NC|KO|TKO|SUB|UNA|SPL|MAJ|TAP|DRW|DQ|PENDING)\b', name.upper())
                    for name in names)):
            raise ValueError
        return names
    first, second = (ROW.fullmatch(row) for row, _ in pair)
    if not first or not second or not first[1] or second[1] or first.groups()[3:] != second.groups()[3:]:
        raise ValueError
    method = METHODS[first[4]]
    number, scheduled = int(first[5]), int(first[1])
    if not 1 <= number <= scheduled <= (5 if sport == 'mma' else 12):
        raise ValueError
    sides = {first[3], second[3]}
    if sides != {'DRW': {'DRAW'}, 'NC': {'NC'}}.get(first[4], {'W', 'L'}):
        raise ValueError
    if (method.endswith('decision') or method == 'Draw') and number != scheduled:
        raise ValueError
    names = [_name(first[2]), _name(second[2])]
    if second[3] == 'W':
        names.reverse()
    clock = ''
    if method in ('KO', 'TKO', 'Submission'):
        if sport == 'boxing' and method == 'Submission':
            raise ValueError
        notes = ' '.join(' '.join(note for _, note in pair).lower().split())
        clock = _clock(notes, sport, number)
        if method == 'Submission':
            holds = {hold for token, hold in HOLDS.items() if re.search(rf'\b{token}\b', notes)}
            if len(holds) == 1:
                method += f' ({holds.pop()})'
        elif method == 'KO' and '(body shot)' in notes:
            method += ' (body shot)'
    return dict(winner=names[0], loser=names[1], method=method, round=number, time=clock, sport=sport)


def read_sheet(day, url, content, metadata=None):
    """Only matching PENDING rows on both sides can stand in for a verdict."""
    if not metadata or not content or len(content) > 8_000_000 or not content.startswith(b'%PDF-'):
        return None
    try:
        if (not _approved(day, url) or not re.fullmatch(r"[A-Za-z][A-Za-z .’'-]{1,60}", metadata['city'])
                or not re.fullmatch(r"[\w&., ()’'-]{2,95}", metadata['venue'])):
            return None
        doc = PdfReader(BytesIO(content))
        if doc.is_encrypted or not 1 <= len(doc.pages) <= 16:
            return None
        bouts, pending, promoters = [], [], set()
        for page in doc.pages:
            text = page.extract_text(extraction_mode='layout', layout_mode_space_vertically=False)
            for item in _page(text, day, metadata):
                if isinstance(item, tuple):
                    pending.append(item)
                else:
                    bouts.append(item)
            # The public Promoter field uses LAST, FIRST and sits next to the
            # commission staff column. Don't take a name from an adjacent cell.
            header = text.partition('Rounds')[0]
            for name in re.findall(r'(?m)^ *Promoter: +(.+?)(?: {2,}|$)', header):
                try:
                    promoters.add(_name(name))
                except ValueError:
                    continue
        names = [_key(b[k]) for b in bouts for k in ('winner', 'loser')]
        names.extend(_key(name) for pair in pending for name in pair)
        if not bouts or len(set(names)) != len(names):
            return None
    except (ValueError, TypeError, IndexError, KeyError, AttributeError, OverflowError, RuntimeError, PyPdfError):
        return None
    title = 'MMA' if metadata['sport'] == 'mma' else 'Boxing'
    sheet = dict(slug='', state='pa', date=day, event=f"{title} at {metadata['venue']}", city=metadata['city'],
                 source='Pennsylvania State Athletic Commission', url=url, extra=[], complete=not pending, bouts=bouts)
    if pending:
        sheet['listed_count'] = len(bouts) + len(pending)
    if len(promoters) == 1:
        sheet['promoter'] = promoters.pop()
    return sheet

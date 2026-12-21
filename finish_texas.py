"""Read Texas commission result sheets, including the individual sports on hybrid shows."""
import csv
from datetime import datetime
from io import BytesIO, StringIO
import re
from urllib.parse import urljoin

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from regional_polls import matchup_for


DOMAINS = ('www.tdlr.texas.gov',)
INDEX = 'https://www.tdlr.texas.gov/sports/_events-list.csv'
SHEET = re.compile(r'https://www\.tdlr\.texas\.gov/sports/results/(\d{4}-\d\d-\d\d)-(\d{8})-[\w-]+\.pdf')
DISCIPLINES = {'MMA': 'mma', 'BOXING': 'boxing', 'KB': '', 'KICK BOXING': '', 'KICKBOXING': '',
               'MUY THAI': '', 'MUAY THAI': '', 'MT': ''}
ORDINALS = ('FIRST', 'SECOND', 'THIRD', 'FOURTH', 'FIFTH', 'SIXTH', 'SEVENTH', 'EIGHTH',
            'NINTH', 'TENTH', 'ELEVENTH', 'TWELFTH')
CLOCK = re.compile(r'(?<![\d:])(\d?):{1,2}([0-5]\d)\s+(?:OF (?:THE )?)?(?:ROUND )?(' + '|'.join(ORDINALS) +
                   r'|\d{1,2})(?:ST|ND|RD|TH)?\b')
METHODS = {
    'KO': 'KO', 'TKO': 'TKO', 'SUBMISSION': 'Submission', 'SUBMISSON': 'Submission',
    'DECISION': 'Decision', 'DRAW': 'Draw', 'SPLIT DRAW': 'Split draw', 'MAJORITY DRAW': 'Majority draw',
    'UNANIMOUS DRAW': 'Unanimous draw', 'NO CONTEST': 'No contest',
    'NO DECISION': 'No contest', 'DQ': 'DQ', 'REAR NAKED CHOKE': 'Submission (rear-naked choke)',
    'ARMBAR': 'Submission (armbar)', 'GUILLOTINE CHOKE': 'Submission (guillotine choke)',
    'TRIANGLE CHOKE': 'Submission (triangle choke)', 'ARM TRIANGLE': 'Submission (arm triangle)',
}


def discover(start, end, get):
    """The category on the index can be kickboxing even when the card also has MMA."""
    text = (get(INDEX) or b'').decode('utf-8-sig', errors='replace')
    seen = set()
    reader = csv.DictReader(StringIO(text), skipinitialspace=True)
    if not {'DATE', 'PROMOTER', 'CATEGORY', 'LOCATION', 'RESULTS'} <= set(reader.fieldnames or []):
        raise ValueError('Unrecognized Texas events index')
    for row in reader:
        try:
            day = datetime.strptime(row['DATE'].strip(), '%m/%d/%Y').date()
        except (ValueError, KeyError, AttributeError):
            continue
        if not start <= day <= end or 'cancel' in (row.get('NOTES') or '').lower():
            continue
        url = urljoin(INDEX, (row.get('RESULTS') or '').strip())
        match = SHEET.fullmatch(url)
        if match and match[1] == day.isoformat() and url not in seen:
            seen.add(url)
            yield day.isoformat(), url, {k: (row.get(k) or '').strip() for k in ('LOCATION', 'CATEGORY', 'PROMOTER')}


def _header(text, day, number):
    if 'Texas Dept. of Licensing and Regulation' not in text:
        raise ValueError('Unknown report')
    info = re.search(r'Date:\s*(\d+/\d+/\d+)\s+Event\s*#\s*:?\s*(\d+)\b', text, re.I)
    place = re.search(r"City:\s*([\w .'-]+?)(?:,\s*TX\.?)?\s+PROMOTER:? *([^\n]+)", text, re.I)
    if not info or not place or info[2] != number:
        raise ValueError('Missing event identity')
    fmt = '%m/%d/%Y' if len(info[1].split('/')[-1]) == 4 else '%m/%d/%y'
    if datetime.strptime(info[1], fmt).date().isoformat() != day:
        raise ValueError('Event date mismatch')
    city, promoter = (part.strip() for part in place.groups())
    if (not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,60}", city)
            or not re.fullmatch(r"[\w &'.,/-]{2,75}", promoter)):
        raise ValueError('Invalid event identity')
    return city.title(), promoter


def _rows(layout):
    """Retain column breaks. A single four-line bout can span two PDF pages."""
    lines = layout.upper().splitlines()
    index, = [i for i, line in enumerate(lines) if 'BOUT #' in line and 'RESULTS/REMARKS' in line]
    col = lines[index].index('RESIDENCE')
    header = ' '.join(lines[index-1:index+1])
    if ('BOXERS' in header) == ('MMA ID' in header):
        raise ValueError('Unknown license type')
    for line in lines[index+1:]:
        if not line.strip():
            continue
        cells = re.split(r' {2,}', line.strip())
        # On boxing sheets a referee surname often precedes the second boxer.
        if cells[0].isdigit() or len(line) - len(line.lstrip()) < col * .8:
            label = cells.pop(0)
        else:
            label = ''
        yield label, cells, 'boxing' if 'BOXERS' in header else 'mma'


def _name(cells, plain):
    parts = []
    for cell in cells:
        if any(c.isdigit() for c in cell) or cell == 'APP IN':
            break
        parts.append(cell)
    name = ' '.join(parts).replace('- ', '-')
    # Layout extraction inserts a space after wide glyphs on some sheets.
    joined = name.replace('W ', 'W')
    if name not in plain and joined in plain:
        name = joined
    if (not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .’'-]){1,70}", name)
            or len(name.split()) < 2 or re.search(r'\b(TBD|UNKNOWN|PENDING)\b', name)):
        raise ValueError('Missing contestant')
    return re.sub(r'\bMc([a-z])', lambda m: 'Mc' + m[1].upper(), name.title())


def _decision(block, side):
    # Only describe the split when three legible score pairs agree with the verdict.
    scores = []
    for _, cells, _ in block[1:]:
        text = ' '.join(c for c in cells if '/' not in c)
        score = re.search(r'(\d{2,3})(?:\s*-\s*|\s+)(\d{2,3})$', text)
        if not score:
            return 'Decision', []
        a, b = map(int, score.groups())
        # TDLR columns follow contestant order. Publish the winner's column first.
        scores.append([b, a] if side else [a, b])
    votes = sum(a > b for a, b in scores)
    if votes < 2:
        raise ValueError('Contradictory scores')
    if votes == 3:
        return 'Unanimous decision', scores
    return ('Majority decision' if any(a == b for a, b in scores) else 'Split decision'), scores


def _bout(block, sport, event, plain):
    names = [_name(block[i][1], plain) for i in (0, 2)]
    top = block[0][1]
    result = ' '.join(top).split('APP IN')[-1]
    result = re.split(r'\d+/\d+/\d+', result)[-1].strip().removeprefix('TITLE ')
    body = ' '.join(' '.join(cells) for _, cells, _ in block[1:])
    # In the boxing form the scheduled rounds cell can abut the clock.
    if sport == 'boxing':
        body = body.replace('OF THRIRD ROUND', 'OF THIRD ROUND').replace('OF FRIST ROUND', 'OF FIRST ROUND')
        body = re.sub(r'\b(?:[4-9]|10|12)([0-3]:[0-5]\d ROUND )', r'\1', body)
    scheduled = re.search(r'\b(\d{1,2})X([235])', body)
    if scheduled:
        if not 1 <= int(scheduled[1]) <= (5 if sport == 'mma' else 12):
            raise ValueError('Invalid schedule')
        body = body[scheduled.end():].strip()
    if sport == 'mma' and result in ('PENDING', 'RESULT PENDING'):
        # A numbered MMA pairing with an explicit pending result must not
        # contain a verdict, stoppage clock or judges' scores elsewhere.
        if (not scheduled or not matchup_for(*names) or block[1][1][-1] != scheduled[0]
                or not re.fullmatch(r'\d+/\d+/\d+', block[2][1][-1])
                or len(block[3][1]) != 2 or block[3][1][-1] != 'GOOD' or CLOCK.search(body)):
            raise ValueError('Conflicting pending result')
        return tuple(names)
    # TDLR printed these errors on event 20270069. The commission sheet and
    # Tapology event 149657 agree on Hills, Gordon and Pease by rear-naked choke.
    if event == '20270069':
        if names == ['Lexi Hills', 'Maci Jae Adkins'] and result == 'HILL BY REAR NAKED CHOKE':
            result = 'HILLS BY REAR NAKED CHOKE'
        result = result.replace('READ NAKED CHOKE', 'REAR NAKED CHOKE').replace('REAR NAKED CHOHE', 'REAR NAKED CHOKE')
    if result.endswith('DRAW') or result in ('NO DECISION', 'NO CONTEST'):
        side, method = 0, METHODS[result]
    else:
        surname, sep, how = result.partition(' BY')
        if not sep or not surname:
            raise ValueError('Missing winner')
        if surname not in plain and surname.replace('W ', 'W') in plain:
            surname = surname.replace('W ', 'W')
        side, = [i for i, name in enumerate(names)
                 if (' ' + name.upper().replace('-', ' ')).endswith(' ' + surname.replace('-', ' '))]
        how = how.strip()
        if how == 'REAR' and body.startswith('NAKED CHOKE'):
            how = 'REAR NAKED CHOKE'
        method = METHODS[how]
    rnd, clock, scores = None, '', []
    if method == 'No contest' and not CLOCK.search(body):
        return dict(winner=names[0], loser=names[1], method=method, round=None, time='', sport=sport)
    if method == 'Decision' or method.lower().endswith('draw'):
        if CLOCK.search(body):
            raise ValueError('Clock contradicts decision')
        if method == 'Decision':
            method, scores = _decision(block, side)
        if scheduled:
            rnd = int(scheduled[1])
    else:
        stamp, = CLOCK.findall(body)
        minute, second, value = stamp
        minute = minute or '0'
        clock = f'{minute}:{second}'
        rnd = int(value) if value.isdigit() else ORDINALS.index(value) + 1
        limit = int(scheduled[2]) if scheduled else (3 if sport == 'boxing' else 5)
        if not (0 < int(minute) * 60 + int(second) <= limit * 60 and 1 <= rnd <= 12):
            raise ValueError('Invalid stoppage time')
        if scheduled and rnd > int(scheduled[1]):
            raise ValueError('Invalid round')
    bout = dict(winner=names[side], loser=names[1-side], method=method, round=rnd, time=clock, sport=sport)
    max_score = 10 * (rnd or (5 if sport == 'mma' else 12))
    if scores and all(0 < score <= max_score for card in scores for score in card):
        bout['scores'] = scores
    return bout


def _parse(day, url, pages, metadata):
    match = SHEET.fullmatch(url)
    if not match or match[1] != day:
        return None
    number = match[2]
    rows, texts, headers = [], [], set()
    for plain, layout in pages:
        headers.add(_header(plain, day, number))
        texts.append(plain)
        rows.extend(_rows(layout))
    (city, promoter), = headers
    text = ' '.join(' '.join(texts).upper().split())
    title = promoter.title()
    category = ''
    if metadata is not None:
        title = metadata['PROMOTER']
        category = metadata['CATEGORY'].lower().replace('mixed martial arts', 'mma')
        if (city.casefold() != metadata['LOCATION'].casefold()
                or not re.fullmatch(r"[\w &'.,/-]{2,75}", title)
                or title.split()[0].casefold() != promoter.split()[0].casefold()):
            return None
    if not rows or len(rows) % 4:
        return None
    labeled = any(label in DISCIPLINES for label, _, _ in rows)
    if not labeled:
        default, = {kind for _, _, kind in rows}
        # Kickboxing and Muay Thai also use MMA IDs. Never use that column
        # as the sole evidence of the discipline on an unlabeled sheet.
        if default == 'mma' and not metadata:
            return None
        if metadata and re.sub(r'^(?:amateur|pro|professional) ', '', category) != default:
            return None
    bouts, seen, pending = [], set(), set()
    for i in range(0, len(rows), 4):
        block = rows[i:i+4]
        if block[1][0] != str(i // 4 + 1):
            return None
        if labeled:
            sport, = [DISCIPLINES[tag] for tag, _, _ in block if tag in DISCIPLINES]
            if not sport:
                continue
        else:
            sport = default
        bout = _bout(block, sport, number, text)
        if isinstance(bout, tuple):
            if any(name in pending or any(name in pair for pair in seen) for name in bout):
                return None
            pending.update(bout)
            continue
        # A mixed show's index label can refer to a different discipline.
        if category == 'amateur ' + sport:
            bout['level'] = 'amateur'
        elif category in ('pro ' + sport, 'professional ' + sport):
            bout['level'] = 'pro'
        pair = frozenset((bout['winner'], bout['loser']))
        if len(pair) != 2 or pair in seen or pair & pending:
            return None
        seen.add(pair)
        bouts.append(bout)
    if bouts:
        sheet = dict(slug='', state='tx', date=day, event=title, promoter=title, city=city, complete=not pending,
                     source=f'Texas Department of Licensing and Regulation, event {number}',
                     url=url, extra=[], bouts=bouts)
        if pending:
            sheet['listed_count'] = sum(b['sport'] == 'mma' for b in bouts) + len(pending) // 2
        return sheet


def read_sheet(day, url, content, metadata=None):
    try:
        if not content or not content.startswith(b'%PDF-') or len(content) > 8_000_000:
            return None
        pdf = PdfReader(BytesIO(content))
        if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 12:
            return None
        pages = ((p.extract_text(), p.extract_text(extraction_mode='layout', layout_mode_space_vertically=False,
                                                  layout_mode_scale_weight=2.0)) for p in pdf.pages)
        return _parse(day, url, pages, metadata)
    except (PyPdfError, ValueError, KeyError, IndexError, TypeError, OverflowError, AttributeError):
        return None

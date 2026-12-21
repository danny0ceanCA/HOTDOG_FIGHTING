"""Louisiana's boxing score sheets, electronic forms and flattened MMA reports."""
from datetime import date, datetime
from io import BytesIO
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import DecodedStreamObject, NameObject

from finish_louisiana_scan import scan_document
from finish_results import registry_name
from regional_polls import matchup_for


DOMAINS = ('lsacomm.com',)
INDEX = 'https://lsacomm.com/new-result/events-list/'
PDF = re.compile(r'https://lsacomm\.com/wp-content/uploads/20\d\d/\d\d/[\w.-]+\.(?i:pdf)')
SOURCE = 'Louisiana State Athletic Commission'
DECISION = re.compile(r'(unanimous|split|majority) decision', re.I)
CLOCK = r'([0-5]:[0-5]\d)'


def discover(start, end, get):
    """The index supplies event names and sports omitted from boxing PDFs."""
    listings = {}
    for tr in BeautifulSoup(get(INDEX) or b'', 'html.parser').select('table tr'):
        cells = tr.find_all('td')
        if len(cells) != 6 or len(cells[5].select('a[href]')) != 1:
            continue
        stamp, event, location, year, sport, label = (
            ' '.join(c.get_text(' ', strip=True).split()) for c in cells)
        if sport.lower() not in ('boxing', 'mma') or label.lower() != 'results' or not event:
            continue
        if re.search(r'\b(wrestling|kickboxing|muay thai|bare.knuckle|team boxing)\b', event, re.I):
            continue
        try:
            day = datetime.strptime(stamp, '%B %d, %Y').date()
            url = urljoin(INDEX, cells[5].select_one('a[href]')['href'])
        except ValueError:
            continue
        if not PDF.fullmatch(url) or str(day.year) != year:
            continue
        city = location.split(' - ')[-1].removesuffix(', LA').strip()
        row = (day.isoformat(), url, dict(event=event, city=city, sport=sport.lower()))
        if listings.setdefault(url, row) != row:
            listings[url] = None
    if not listings:
        raise ValueError('Unrecognized Louisiana results index')
    for row in listings.values():
        if row and start.isoformat() <= row[0] <= end.isoformat():
            yield row


def _check_pair(first, second):
    if first.casefold() == second.casefold():
        raise ValueError
    for name in (first, second):
        if len(name.split()) < 2 or not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .’'-])+", name):
            raise ValueError


def _bout(first, second, winner, method, number, clock, sport):
    _check_pair(first, second)
    if not 1 <= number <= (5 if sport == 'mma' else 12) or winner not in (first, second):
        raise ValueError
    if clock and (not re.fullmatch(CLOCK, clock) or clock > ('5:00' if sport == 'mma' else '3:00')):
        raise ValueError
    return dict(winner=winner, loser=second if winner == first else first, sport=sport,
                method=method, round=number, time=clock)


def _scores(bout, pairs):
    """Keep only three complete winner-first cards that support the stated result."""
    if not DECISION.fullmatch(bout['method']) or not all(
            re.fullmatch(r'\d{1,3}', value) for pair in pairs for value in pair):
        return
    scores = [[int(a), int(b)] for a, b in pairs]
    if len(scores) != 3 or any(not 0 < s <= 10 * bout['round'] for card in scores for s in card):
        return
    votes = (sum(a > b for a, b in scores), sum(a == b for a, b in scores))
    if votes == {'Split': (2, 0), 'Majority': (2, 1), 'Unanimous': (3, 0)}[bout['method'].split()[0]]:
        bout['scores'] = scores


def _boxing_page(page, day, city):
    # Some LSAC workbooks export sideways. Rotate the original stream without
    # re-encoding embedded fonts, so the layout reader retains cell boundaries.
    if page.rotation == 90:
        stream = DecodedStreamObject()
        prefix = f'q 0 -1 1 0 0 {page.mediabox.width} cm\n'.encode()
        stream.set_data(prefix + page.get_contents().get_data() + b'\nQ')
        page[NameObject('/Contents')] = stream
    text = page.extract_text(extraction_mode='layout', layout_mode_space_vertically=False)
    rows = [re.split(r'\s{2,}', line.strip()) for line in text.splitlines() if line.strip()]
    index, = [i for i, row in enumerate(rows) if row[:2] == ['Contestants', 'Results']]
    header = [cell for row in rows[:index] for cell in row]
    if 'Louisiana State' not in header or 'Athletic Commission' not in header or 'Rds' not in rows[index]:
        raise ValueError
    if header.count('Date:') != 1 or header.count('Location:') != 1:
        raise ValueError
    stamp = header[header.index('Date:') + 1]
    site = header[header.index('Location:') + 1].split(' - ')[-1].removesuffix(', LA')
    if datetime.strptime(stamp, '%m/%d/%Y').date().isoformat() != day or site.casefold() != city.casefold():
        raise ValueError
    # Each contestant pair occupies exactly five lines. Never use suspension
    # remarks as evidence of a stoppage or of which boxer won.
    rows = rows[index + 1:]
    if not rows or len(rows) % 5:
        raise ValueError
    for i in range(0, len(rows), 5):
        top, label, result, bottom, timing = rows[i:i + 5]
        if label[1] != 'Winner' or result[0] != 'VS':
            raise ValueError
        rounds = [int(cell) for cell in result[3:] if cell.isdecimal()]
        if len(rounds) not in (1, 3) or not 1 <= rounds[-1] <= 12:
            raise ValueError
        winner, method, number, clock = result[1], bottom[1], rounds[-1], ''
        if (DECISION.fullmatch(winner) or DECISION.fullmatch(method)) and ' in the ' in timing[1]:
            raise ValueError
        if method.upper() == 'DRAW' and DECISION.fullmatch(winner):
            method, winner = winner.split()[0].capitalize() + ' draw', top[0]
        elif DECISION.fullmatch(method):
            method = method.capitalize()
        else:
            method = {'byko': 'KO', 'byknockout': 'KO', 'bytko': 'TKO',
                      'bydisqualification': 'Disqualification'}[method.lower().replace(' ', '')]
            match = re.fullmatch(CLOCK + r' in the (\d+)(?:st|nd|rd|th)', timing[1], re.I)
            if not match or int(match[2]) > number:
                raise ValueError
            clock, number = match[1], int(match[2])
        bout = _bout(top[0], bottom[0], winner, method, number, clock, 'boxing')
        if DECISION.fullmatch(method):
            # The boxing form scores top and bottom contestants in that order.
            pairs = [result[3:5], bottom[3:5], timing[2:4]]
            if all(len(pair) == 2 for pair in pairs):
                _scores(bout, pairs if winner == top[0] else [pair[::-1] for pair in pairs])
        yield bout


def _mma_form(fields, day, event, city, pending):
    """Use the commission's selected winner radio button, never bout order."""
    data = {k: str(v.get('/V') or '').strip() for k, v in fields.items()}
    stamp = date(*(int(data['Date' + part]) for part in ('Year', 'Month', 'Day')))
    title = re.sub('fighting championship', 'fc', data['EventName'].casefold())
    if (stamp.isoformat() != day or data['EventState'] not in ('Louisiana', 'LA')
            or data['EventCity'].casefold() != city.casefold()
            or title != re.sub('fighting championship', 'fc', event.casefold())):
        raise ValueError
    rows = sorted({int(m[1]) for key, value in data.items() if value and
                   (m := re.fullmatch(r'boutRow(\d+)-(?:bout|fighter[12]Name|winningMethod)', key))})
    if rows != list(range(1, len(rows) + 1)):
        raise ValueError
    for n in rows:
        prefix = f'boutRow{n}-'
        sport = data[prefix + 'discipline(JL)'].lower()
        if data[prefix + 'bout'] != str(n) or sport not in ('mma', 'boxing'):
            raise ValueError
        first, second = (data[prefix + 'fighter' + c + 'Name'] for c in '12')
        corner = data[prefix + 'winner_fighter']
        scheduled = int(data[prefix + 'rounds'])
        method, clock = data[prefix + 'winningMethod'], data[prefix + 'winningTime']
        if sport == 'mma' and corner in ('', '/Off'):
            # A blank outcome on a numbered form is different from a partial
            # ruling, unreadable PDF or ambiguous winner mark in a scan.
            _check_pair(first, second)
            if (not 1 <= scheduled <= 5 or method.casefold() not in ('', 'pending', 'result pending')
                    or data[prefix + 'winningRound'] or clock
                    or any(v for k, v in data.items() if k.startswith(prefix + 'judge') and k.endswith('Score'))
                    or not matchup_for(first, second)):
                raise ValueError
            pending.append((first, second))
            continue
        winner = {'/1': first, '/2': second}[corner]
        number = int(data[prefix + 'winningRound'])
        if DECISION.fullmatch(method) and number == scheduled and clock == 'End':
            method, clock = method.capitalize(), ''
        else:
            kind, _, detail = method.partition(' - ')
            if (not number <= scheduled <= (5 if sport == 'mma' else 12) or kind not in ('TKO', 'KO', 'Submission')
                    or (sport == 'boxing' and kind == 'Submission') or not re.fullmatch(CLOCK, clock)):
                raise ValueError
            if ((kind == 'Submission' and detail in ('Kimura', 'Rear Naked Choke'))
                    or (kind == 'TKO' and detail == 'Doctor Stoppage')):
                method = f'{kind} ({detail.lower()})'
            else:
                method = kind
        bout = _bout(first, second, winner, method, number, clock, sport)
        # The status control is Pro above Am. Judge fields are already
        # winner/loser columns, regardless of which corner was checked.
        level = {'/1': 'pro', '/2': 'amateur'}.get(data.get(prefix + 'status'))
        if level:
            bout['level'] = level
        if DECISION.fullmatch(method):
            _scores(bout, [[data.get(f'{prefix}judge{i}{side}Score', '') for side in ('winners', 'losers')]
                           for i in (1, 2, 3)])
        yield bout


def _event_name(value):
    title = value.casefold().replace('championships ', 'championship ')
    # The commission printed an extra L on the Bossier City report for RDC 28.
    if title == 'real deall championship 28':
        title = 'real deal championship 28'
    aliases = {'bayou fighting championship': 'bfc', 'caged warrior championship': 'cwc',
               'american kombat alliance': 'aka', 'ragin fighting championship': 'rfc',
               'ragin fc': 'rfc', 'titan combat championship': 'tcc'}
    match = re.fullmatch(r'([a-z ]+) (\d+)(?: - ([a-z]+\d+))?', title)
    if match and match[1] in aliases:
        abbreviation = aliases[match[1]]
        if not match[3] or match[3] == abbreviation + match[2]:
            return f'{abbreviation} {match[2]}'
    return title


def _scanned_bouts(content, day, event, city):
    scan = scan_document(content)
    if not scan or scan['date'] != day or _event_name(scan['event']) != _event_name(event):
        return
    if scan['city'].casefold() != city.casefold().replace('air force base', 'afb'):
        return
    for row in scan['bouts']:
        sport = row['sport']
        if sport not in ('mma', 'boxing'):
            continue
        method, number, clock = row['method'], row['round'], row['time']
        if not 1 <= number <= row['scheduled'] <= (5 if sport == 'mma' else 12):
            raise ValueError('Invalid round')
        if method == 'Draw' or DECISION.fullmatch(method):
            if number != row['scheduled'] or clock != 'End':
                raise ValueError('Incomplete decision')
            clock = ''
        elif (not clock or clock == '0:00' or (sport == 'boxing' and 'submission' in method.lower())):
            raise ValueError('Invalid stoppage')
        winner = registry_name(row['winner'])
        yield _bout(winner, registry_name(row['loser']), winner, method, number, clock, sport)


def read_sheet(day, url, content, metadata=None):
    """Use optical recognition only for the commission's image-only MMA form."""
    if not metadata or not PDF.fullmatch(url or '') or not content or not content.startswith(b'%PDF-'):
        return None
    try:
        event, city = metadata['event'], metadata['city']
        reader = PdfReader(BytesIO(content))
        if not event or not city or reader.is_encrypted or not 1 <= len(reader.pages) <= 10:
            return None
        promoter = ''
        pending = []
        if metadata['sport'] == 'boxing':
            bouts = [bout for page in reader.pages for bout in _boxing_page(page, day, city)]
            # In the flat text layer the public promoter appears on its own
            # line immediately before the matchmaker label.
            names = re.findall(r'(?m)^Promoter: *\n([^\n]+)\nMatchmaker:', reader.pages[0].extract_text())
            if len(names) == 1:
                promoter = names[0].strip()
        elif metadata['sport'] == 'mma':
            header = reader.pages[0].extract_text().strip()
            if 'MIXED MARTIAL ARTS BOUT RESULTS' in header:
                fields = reader.get_fields() or {}
                bouts = list(_mma_form(fields, day, event, city, pending))
                promoter = str(fields.get('EventPromoter', {}).get('/V') or '').strip()
            elif not header and not reader.get_fields() and len(reader.pages) <= 5:
                bouts = list(_scanned_bouts(content, day, event, city))
            else:
                return None
        else:
            return None
        names = [b[key].casefold() for b in bouts for key in ('winner', 'loser')]
        names.extend(name.casefold() for pair in pending for name in pair)
        if not bouts or len(set(names)) != len(names):
            return None
        sheet = dict(slug='', state='la', date=day, event=event, city=city, source=SOURCE,
                     url=url, extra=[], complete=not pending, bouts=bouts)
        if pending:
            sheet['listed_count'] = sum(b['sport'] == 'mma' for b in bouts) + len(pending)
        if (re.fullmatch(r"[A-Za-z][A-Za-z &'.,’-]{1,70}", promoter) and len(promoter.split()) > 1
                and promoter.lower() not in ('not listed', 'not available', 'to be announced', 'to be determined')):
            sheet['promoter'] = promoter
        return sheet
    except (PyPdfError, ValueError, KeyError, TypeError, IndexError, AttributeError, RuntimeError):
        return None

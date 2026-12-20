"""Louisiana's published boxing score sheets and electronic MMA result forms."""
from datetime import date, datetime
from io import BytesIO
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import DecodedStreamObject, NameObject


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


def _bout(first, second, winner, method, number, clock, sport):
    if (not 1 <= number <= (5 if sport == 'mma' else 12) or winner not in (first, second)
            or first.casefold() == second.casefold()):
        raise ValueError
    for name in (first, second):
        if len(name.split()) < 2 or not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .’'-])+", name):
            raise ValueError
    if clock and (not re.fullmatch(CLOCK, clock) or clock > ('5:00' if sport == 'mma' else '3:00')):
        raise ValueError
    return dict(winner=winner, loser=second if winner == first else first, sport=sport,
                method=method, round=number, time=clock)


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
        yield _bout(top[0], bottom[0], winner, method, number, clock, 'boxing')


def _mma_form(fields, day, event, city):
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
        winner = {'/1': first, '/2': second}[data[prefix + 'winner_fighter']]
        number, scheduled = int(data[prefix + 'winningRound']), int(data[prefix + 'rounds'])
        method, clock = data[prefix + 'winningMethod'], data[prefix + 'winningTime']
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
        yield _bout(first, second, winner, method, number, clock, sport)


def read_sheet(day, url, content, metadata=None):
    """Reject scanned forms, wrong dates and locations, and partial or unscorable cards."""
    if not metadata or not PDF.fullmatch(url or '') or not content or not content.startswith(b'%PDF-'):
        return None
    try:
        event, city = metadata['event'], metadata['city']
        reader = PdfReader(BytesIO(content))
        if not event or not city or reader.is_encrypted or not 1 <= len(reader.pages) <= 10:
            return None
        if metadata['sport'] == 'boxing':
            bouts = [bout for page in reader.pages for bout in _boxing_page(page, day, city)]
        elif metadata['sport'] == 'mma' and 'MIXED MARTIAL ARTS BOUT RESULTS' in reader.pages[0].extract_text():
            bouts = list(_mma_form(reader.get_fields() or {}, day, event, city))
        else:
            return None
        names = [b[key].casefold() for b in bouts for key in ('winner', 'loser')]
        if not bouts or len(set(names)) != len(names):
            return None
        return dict(slug='', state='la', date=day, event=event, city=city, source=SOURCE,
                    url=url, extra=[], complete=True, bouts=bouts)
    except (PyPdfError, ValueError, KeyError, TypeError, IndexError, AttributeError, RuntimeError):
        return None

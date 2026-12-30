"""Read explicit bout outcomes from public, event-specific result sheets."""
from datetime import date
from http.client import HTTPException
import re
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from amateur_events import _camo_bouts, _camo_start
from mma_discovery import comparable, local_day
from monday_finish import BARE_KNUCKLE, is_bare_knuckle, provisional_count
from nationwide_store import STATES
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_polls import matchup_for
from ufc_events import fetch_html


UUID = r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}'
REGISTRY_PATH = re.compile(rf'/events/[^/?#]+:({UUID})/?', re.I)
PROFILE_PATHS = {
    'registry': re.compile(r'/fighters/[a-z0-9_-]+:([a-f0-9]{16})/?', re.I | re.ASCII),
    'camo': re.compile(rf'/fighters/({UUID})/?', re.I),
}
METHOD = (r'(?:(?:unanimous |split |majority |technical )?decision|KO|TKO(?:/RSC)?|RSC|'
          r'(?:technical )?(?:knockout|submission)|disqualification|DQ|retirement)'
          r"(?: \([\w.,/'’ -]{1,85}\))?")
CLOCK = r'(0?[0-9]:[0-5][0-9]|10:00)'
ROUND = r'([1-9]|1[0-2])'
OUTCOME = re.compile(rf'(.+?) defeated (.+?) by ({METHOD})(?: at {CLOCK})? of Round {ROUND}', re.I)
MAJOR = re.compile(r"\b(?:UFC|PFL|Bellator|ONE (?:Fight Night|Championship|Friday Fights)|"
                   r"Ultimate Fighting Championship|Professional Fighters League|Dana White's Contender Series)\b", re.I)
OTHER_SPORT = re.compile(r'\b(?:grappling|hybrid|BJJ|jiu.jitsu|kickboxing|muay thai|karate)\b|'
                         + BARE_KNUCKLE.pattern, re.I)


def source_identity(url):
    if not isinstance(url, str) or len(url) > 1024 or any(ord(ch) < 33 for ch in url):
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if parsed.scheme != 'https' or parsed.query or parsed.fragment:
        return None
    if parsed.netloc in ('combatreg.com', 'www.combatreg.com'):
        matched = REGISTRY_PATH.fullmatch(unquote(parsed.path))
        if matched:
            return 'Combat Registry', matched[1].lower()
    if parsed.netloc in ('camomma.org', 'www.camomma.org') and re.fullmatch(r'/events/[a-z0-9-]+/?', parsed.path):
        return 'CAMO', parsed.path.rstrip('/')


def registry_name(name):
    # Fighter links can insert a quoted nickname that the result omits.
    name = re.sub(r'(?<=\s)(?:"[^"]{1,60}"|“[^”]{1,60}”)(?=\s)', '', name, count=1)
    return ' '.join(name.split())


def add_profile_ids(bout, source, names_and_links):
    """Attach stable IDs by fighter name, independent of corner order."""
    normalize = registry_name if source == 'registry' else str.strip
    profiles = {}
    for name, href in names_and_links:
        match = PROFILE_PATHS[source].fullmatch(href)
        if match and name.strip():
            entry = source + ':' + match[1].lower(), href
            if profiles.setdefault(normalize(name), entry) != entry:
                return
    if len({profile for profile, _ in profiles.values()}) != len(profiles):
        return
    for side in ('winner', 'loser'):
        if entry := profiles.get(normalize(bout[side])):
            bout[side + '_id'] = entry[0]
            if source == 'registry':
                bout[side + '_path'] = entry[1]


def promoter_name(links):
    names = set()
    for link in links:
        name = link.get_text(' ', strip=True)
        if not name and (logo := link.select_one('img[title]')):
            name = logo['title'].strip()
        if name:
            names.add(name)
    return next(iter(names)) if len(names) == 1 else None


def outcome(text, fighters=None, *, sport='mma'):
    match = OUTCOME.fullmatch(text)
    if not match:
        return None
    winner, loser, method, clock, number = match.groups()
    if sport == 'boxing':
        # BOX sheets often give the round alone, even for a stoppage.
        if re.search(r'\bsubmission\b', method, re.I) or (clock and clock_seconds(clock) > 180):
            return None
    elif not clock:
        return None
    if decision := re.fullmatch(r'Decision \((Unanimous|Split|Majority)\)', method, re.I):
        method = decision[1].title() + ' Decision'
    if fighters is not None:
        names = {registry_name(name) for name in fighters}
        if len(fighters) != 2 or len(names) != 2 or names != {registry_name(winner), registry_name(loser)}:
            return None
    if not matchup_for(winner, loser) or min(len(name.split()) for name in (winner, loser)) < 2:
        return None
    if number == '1' and clock in ('0:00', '00:00'):
        clock = ''  # A placeholder clock gives no evidence of a zero-second finish.
    result = dict(winner=winner, loser=loser, method=method, round=int(number), time=clock or '')
    if sport == 'boxing':
        result['sport'] = sport
    return result


def registry_location(address):
    """Read the state at the end of a US address, ignoring venue and city names."""
    address = ' '.join(address.split())
    country = re.search(r'\b(?:United States(?: of America)?|U\.?S(?:\.?A)?)\.?$', address, re.I)
    if not country:
        return None
    venue = address[:country.start()].rstrip(' ,')
    region = re.sub(r'\b\d{5}(?:-\d{4})?$', '', venue).rstrip(' ,')
    # Check the full suffix first so West Virginia cannot be read as Virginia.
    for code, name in sorted(STATES.items(), key=lambda pair: -len(pair[1])):
        if re.search(rf'\b{re.escape(name)}$', region, re.I):
            return code, venue
    # Postal codes can also be ordinary words such as "in" and "or".
    postal = re.search(r'(?:^|[\s,])([A-Z]{2})$', region)
    if postal and postal[1].lower() in STATES:
        return postal[1].lower(), venue
    return None


def registry_results(soup, card):
    root = soup.select_one('main.event--show') or soup
    promoter = promoter_name(a for a in root.select('aside.event--sidebar a[href]')
                             if re.fullmatch(rf'/events/results/promotion/[^/?#:]*:{UUID}/?', a['href'], re.I))
    for node in root.select('aside, footer, nav'):
        node.decompose()
    fields = {}
    for heading in root.select('th'):
        key = heading.get_text(strip=True)
        if key in ('Name:', 'Date/Time:', 'Location:'):
            cell = heading.find_next_sibling('td')
            if cell is None or key in fields:
                return None
            fields[key] = cell.get_text(' ', strip=True)
    location = registry_location(fields.get('Location:', ''))
    if not location or location[0] != card['state'] or local_day(fields.get('Date/Time:', '')) != card['date']:
        return None
    title = comparable(fields.get('Name:', ''))
    name = comparable(card['name'])
    if not title or title != name:
        return None
    heading = soup.title.get_text(' ', strip=True) if soup.title else ''
    if BARE_KNUCKLE.search(heading):
        return None
    sport = card.get('category', 'mma')
    # Registry calendars file hybrid cards under MMA. Require support from the sheet.
    label = card.get('sport_label', '')
    if label == 'MMA & other combat sports':
        label = ''
    if sport == 'boxing':
        # The Registry calendar says Boxing, but the detail page uses BOX.
        heading = re.sub(r'\bBOX(?= Event Results$)', 'Boxing', heading, flags=re.I)
        if comparable(heading) != f'{name} boxing event results':
            return None
        if re.search(r'\bThai (?:Championship )?Boxing\b', heading + ' ' + label, re.I):
            return None
    mixed = bool(OTHER_SPORT.search(heading + ' ' + label) or
                 re.search(r'\b(?:MMA.*boxing|boxing.*MMA)\b', heading + ' ' + label, re.I))
    if not comparable(heading).startswith(name + ' ') or not heading.lower().endswith(' event results'):
        return None
    if not mixed and comparable(heading) != f'{name} {sport} event results':
        return None
    other = 'boxing' if sport == 'mma' else 'mma'
    # A Pro-Am card or a Main Card heading does not establish bout level.
    level = re.fullmatch(rf'(amateur|pro|professional) {sport}', label, re.I)
    results = []
    other_bouts = 0
    for row in root.select('.event--main-fight, .event--basic-fight'):
        row_text = row.get_text(' ', strip=True)
        if OTHER_SPORT.search(row_text) or re.search(rf'\b{other}\b', row_text, re.I):
            if not re.search(rf'\b{sport}\b', row_text, re.I):
                other_bouts += 1
            results.append(None)
            continue
        if mixed and not re.search(rf'\b{sport}\b', row_text, re.I):
            results.append(None)
            continue
        links = [(a.get_text(' ', strip=True), a['href']) for a in row.select('a[href^="/fighters/"]')
                 if a.get_text(strip=True)]
        fighters = {name for name, _ in links}
        lines = [node.get_text(' ', strip=True) for node in row.select('.col-sm-10')]
        bout = outcome(lines[0], fighters, sport=sport) if len(lines) == 1 else None
        if bout:
            add_profile_ids(bout, 'registry', links)
            if level and not mixed:
                bout['level'] = 'amateur' if level[1].casefold() == 'amateur' else 'pro'
            # The two fighter columns must agree. A generic Record field on
            # results pages does not establish either fighter's pre-bout record.
            for title in row.select('.event--title-column'):
                if title.get_text(strip=True) != 'Weight:':
                    continue
                weights = [n.get_text(' ', strip=True) for n in title.find_next_siblings(class_='col-sm-5')]
                if (len(weights) == 2 and weights[0] == weights[1]
                        and re.fullmatch(r"[a-zA-Z' -]+weight|\d{2,3}(?:\.\d+)? lbs?", weights[0], re.I)):
                    bout['weight_class'] = weights[0]
        results.append(bout)
    return results, True, promoter, True, other_bouts


def clock_seconds(clock):
    minutes, seconds = map(int, clock.split(':'))
    return minutes * 60 + seconds


def camo_results(soup, card):
    event = soup.select_one('h1')
    schedule = _camo_start(soup)
    if (card['state'] != 'ca' or card.get('category', 'mma') != 'mma'
            or not event or not schedule or schedule[0] != card['date']):
        return None
    name = comparable(event.get_text(' ', strip=True))
    if name.removeprefix('fxc ') != comparable(card['name']).removeprefix('fxc '):
        return None
    badges = {n.get_text(strip=True).casefold() for n in event.parent.select('[data-slot="badge"]')}
    # CAMO can post individual results days before adding the Completed badge.
    # Only a plain amateur listing may qualify in that interval.
    finalized = 'completed' in badges
    if not finalized and badges != {'amateur'}:
        return None
    promoter = promoter_name(a for a in event.parent.select('a[href^="/promoters/"]')
                             if a.parent.get_text(' ', strip=True).startswith('Promoted by '))
    # The lineup reader restores CAMO's streamed React segments before we inspect winner badges.
    bouts = _camo_bouts(soup)
    if not bouts:
        return None
    consecutive = all(b['number'] == expected for expected, b in enumerate(bouts, 1))
    results = []
    for row in soup.select('[data-slot="card"]'):
        label = next((p for p in row.select('p') if re.fullmatch(r'Bout \d+', p.get_text(' ', strip=True))), None)
        if not label:
            continue
        results.append(None)
        row_text = row.get_text(' ', strip=True)
        if OTHER_SPORT.search(row_text) or re.search(r'\bboxing\b', row_text, re.I):
            continue
        corners = row.select('[title="Red Corner"], [title="Blue Corner"]')
        if len(corners) != 2:
            continue
        links = [c.find_parent('a', href=re.compile(r'^/fighters/')) for c in corners]
        if not all(links):
            continue
        wins = [bool(a.find(string=re.compile(r'^\s*Winner\s*$'))) for a in links]
        if sum(wins) != 1:
            continue
        names = [corner.get_text(' ', strip=True) for corner in corners]
        lines = [p.get_text(' ', strip=True) for p in label.find_next_siblings('p')]
        if len(lines) < 2 or not (stamp := re.fullmatch(rf'R{ROUND}\s*·\s*{CLOCK}', lines[-1])):
            continue
        limits = re.search(rf'\b{ROUND}\s*[×x]\s*{CLOCK}\b', ' '.join(lines[:-2]), re.I)
        if not limits or int(stamp[1]) > int(limits[1]) or clock_seconds(stamp[2]) > clock_seconds(limits[2]):
            continue
        result = f'{names[wins.index(True)]} defeated {names[wins.index(False)]} by {lines[-2]}'
        bout = outcome(f'{result} at {stamp[2]} of Round {stamp[1]}')
        if bout:
            add_profile_ids(bout, 'camo', [(name, link['href']) for name, link in zip(names, links)])
            if 'amateur' in badges:
                bout['level'] = 'amateur'
            if weight := re.match(r'(\d{2,3}(?:\.\d+)? lbs?)\b', lines[0], re.I):
                bout['weight_class'] = weight[1]
        results[-1] = bout
    # Pro-am shows can have professional bouts on a separate sheet.
    return results, 'amateur' in badges and consecutive and len(bouts) == len(results), promoter, finalized


def report(slug, card, source, url, results, full_sheet, promoter=None, finalized=True, other_bouts=0):
    bouts = {}
    for bout in results:
        if bout:
            key = matchup_for(bout['winner'], bout['loser']).key
            if key in bouts:
                return None
            bouts[key] = bout
    if not bouts:
        return None
    sheet = dict(slug=slug, state=card['state'], date=card['date'], event=card['name'],
                 city=card.get('city') or card.get('venue', ''), source=source, url=url,
                 complete=full_sheet and finalized and len(results) == len(bouts), bouts=list(bouts.values()), notes='')
    if not sheet['complete'] and full_sheet and card.get('category', 'mma') == 'mma':
        sheet['listed_count'] = len(results) - other_bouts
    if promoter:
        sheet['promoter'] = promoter
    return sheet


def read_results(slug, card, *, invalidated=None):
    """Read one verified sheet. Add freshly confirmed incomplete URLs to invalidated.

    Missing responses, mismatched events and cached recaps cannot revoke a past result.
    """
    if (not card.get('calendar_visible', True) or card.get('state') not in STATES or not card.get('name')
            or MAJOR.search(card['name'])
            or is_bare_knuckle(card)
            or card.get('category', 'mma') not in ('mma', 'boxing') or not card.get('date')):
        return None
    urls = [card.get('url', ''), *(url for _, url in card.get('lineup_sources', ()))]
    # The same show may have distinct official names, e.g. SSP71 and SSP MMA.
    # Only the site's verified alias can supply an alternate title and URL.
    primary = COVERAGE.get(REGIONAL_EVENT_ALIASES.get(slug))
    camo_url = None
    if (primary and card['state'] == primary.get('state', 'ca') == 'ca'
            and card['date'] == str(primary['date']) and card.get('category', 'mma') == 'mma'):
        alternate = primary.get('official_url')
        if (identity := source_identity(alternate)) and identity[0] == 'CAMO':
            camo_url = alternate
            urls.insert(1, alternate)
    checked = set()
    unavailable = set()
    partial = None
    for url in urls:
        identity = source_identity(url)
        if not identity or identity in checked or len(checked) >= 2:
            continue
        source, key = identity
        # A CAMO alternate has its own event path, independent of the Registry UUID.
        if source == 'Combat Registry' and slug.startswith('registry-') and slug != 'registry-' + key:
            continue
        if source == 'CAMO' and (card['state'] != 'ca' or card.get('category', 'mma') != 'mma'):
            continue
        checked.add(identity)
        try:
            html = card.get('results_html', {}).get(url)
            soup = BeautifulSoup(fetch_html(url) if html is None else html, 'html.parser')
            canonical = soup.select_one('link[rel="canonical"][href]')
            if canonical and source_identity(canonical['href']) != identity:
                continue
            if source == 'CAMO':
                expected = dict(card, name=primary['title']) if url == camo_url else card
                sheet = camo_results(soup, expected)
            else:
                sheet = registry_results(soup, card)
        except (OSError, HTTPException):
            unavailable.add(identity)
            continue
        except ValueError:
            continue
        if not sheet:
            continue
        result = report(slug, card, source, url, *sheet)
        if result and result['complete']:
            return result
        if invalidated is not None and sheet[0]:
            invalidated.add(url)
        if result and (not partial or (provisional_count(result), len(result['bouts'])) >
                       (provisional_count(partial), len(partial['bouts']))):
            partial = result
    if partial:
        return partial
    recap = card.get('recap') or {}
    if (recap.get('type') == 'Recap' and recap.get('title') == card['name'] + ' results'
            and recap.get('published_on') and not OTHER_SPORT.search(card.get('sport_label', ''))
            and 0 <= (date.fromisoformat(recap['published_on']) - date.fromisoformat(card['date'])).days <= 7):
        for _, url in recap.get('sources', []):
            identity = source_identity(url)
            if identity in unavailable and identity[0] == 'Combat Registry':
                lines = recap.get('result_lines') or recap.get('body', '').splitlines()
                rows = [outcome(line, sport=card.get('category', 'mma')) for line in lines]
                return report(slug, card, identity[0], url, rows, False)

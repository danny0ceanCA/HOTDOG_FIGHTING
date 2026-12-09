"""Coverage totals from public Regional cards and their displayed lineups."""

from unicodedata import normalize
from zoneinfo import ZoneInfo

from amateur_coverage import event_bout_lineup
from amateur_events import cached_amateur_lineup, regional_event
from regional_sources import REGIONAL_SOURCES, REGIONAL_STATES

_OPEN_SLOTS = {'', '-', '–', '—', 'tba', 'tbd', 'tbc', 'unknown', 'pending', 'n/a',
               'opponent', 'fighter', 'to be announced', 'to be determined'}


def _listed_name(value):
    name = ' '.join(normalize('NFKC', value or '').casefold().split())
    marker = name.replace('.', '').strip()
    for label in ('opponent', 'fighter'):
        if marker.startswith((label + ' ', label + ':')):
            marker = marker[len(label):].lstrip(' :–—-')
            break
    return '' if marker in _OPEN_SLOTS else name


def regional_coverage_stats(db_file, slugs, now, sport=None):
    local_dates = {code: now.astimezone(ZoneInfo(source.zone)).date().isoformat()
                   for code, source in REGIONAL_SOURCES.items()}
    rows = {code: dict(code=code, state=name, events=0, upcoming=0, with_lineups=0, bouts=0)
            for code, name in REGIONAL_STATES.items()}
    fighters = {code: set() for code in rows}
    for slug in set(slugs):
        event = regional_event(db_file, slug)
        if not event or not event['calendar_visible'] or (sport and event['category'] != sport):
            continue
        code = event['state']
        if code not in rows:
            continue
        row = rows[code]
        row['events'] += 1
        row['upcoming'] += event['end_date'] >= local_dates[code]
        lineup = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        pairs = set()
        for bout in (*lineup, *event.get('promoter_bouts', ())):
            red, blue = (_listed_name(bout.get(corner)) for corner in ('red', 'blue'))
            fighters[code].update(name for name in (red, blue) if name)
            if red and blue and red != blue:
                pairs.add(tuple(sorted((red, blue))))
        row['with_lineups'] += bool(pairs)
        row['bouts'] += len(pairs)
    for code, row in rows.items():
        row['fighters'] = len(fighters[code])
    totals = {metric: sum(row[metric] for row in rows.values())
              for metric in ('events', 'upcoming', 'with_lineups', 'bouts')}
    totals['fighters'] = len(set().union(*fighters.values()))
    return totals, sorted(rows.values(), key=lambda row: (-row['events'], row['state']))

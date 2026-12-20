"""Division comparisons from a single public ratings snapshot."""
from collections import defaultdict
from math import isfinite
import re

from divisions import division_for
from nationwide_store import STATES


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _identity(row):
    # Snapshot rows are already per fighter. Guard against repeated rows
    # without combining two profiles just because they share a name.
    return row.get('profile') or (
        row['name'].casefold(), row.get('last_state'), row.get('source_url'),
        tuple((fight.get('date'), fight.get('opponent')) for fight in row.get('history', ())))


def _states(rows):
    # Show the actual average. For ordering only, give each group three
    # additional observations at the division mean to temper small samples.
    groups = defaultdict(list)
    ratings = []
    for row in rows:
        if not _number(row.get('rating')):
            continue
        ratings.append(row['rating'])
        state = row.get('last_state')
        if state in STATES:
            groups[state].append(row)
    if not ratings:
        return []
    mean = sum(ratings) / len(ratings)
    results = []
    for code, people in groups.items():
        count = len(people)
        if count < 3:
            continue
        ranked = sum(p.get('rank') is not None for p in people)
        confidence = ('High' if count >= 12 and ranked >= 6 else
                      'Medium' if count >= 6 and ranked >= 3 else 'Low')
        total = sum(p['rating'] for p in people)
        adjusted = (total + 3 * mean) / (count + 3)
        state = dict(code=code, count=count, rating=round(total / count, 2),
                     ranked=ranked, confidence=confidence)
        results.append(((-adjusted, -ranked, -count, code), state))
    return [state for _, state in sorted(results)]


def _history(row):
    """Do not attribute an explicitly different weight or ruleset to this division."""
    for fight in row.get('history', ()):
        if fight.get('sport', row['sport']) != row['sport'] or fight.get('level', row['level']) != row['level']:
            continue
        division = fight.get('division') or fight.get('weight_class')
        if division and division_for(row['sport'], division) != row['division']:
            continue
        yield fight


def _notable_wins(row):
    """Count distinct wins over opponents with a winning record after at least three fights."""
    wins = set()
    for fight in _history(row):
        if (fight.get('result') != 'W' or not fight.get('date') or not fight.get('url')
                or not fight.get('opponent')):
            continue
        record = fight.get('opponent_record')
        if not isinstance(record, str) or not re.fullmatch(r'[0-9]{1,3}-[0-9]{1,3}-[0-9]{1,3}', record):
            continue
        won, lost, drawn = map(int, record.split('-'))
        if won > lost and won + lost + drawn >= 3:
            wins.add((fight['date'], fight['opponent'].casefold()))
    return len(wins)


def comparisons(rows):
    """Compare one known sport, level and division. Do not infer a fighter's home state."""
    rows = list(rows)
    pools = {(r.get('sport'), r.get('level'), r.get('division')) for r in rows}
    empty = dict(states=[], unbeaten=[], watch=[])
    if len(pools) != 1:
        return empty
    sport, level, division = pools.pop()
    if (sport not in ('mma', 'boxing') or level not in ('pro', 'amateur')
            or not division or division_for(sport, division) != division):
        return empty
    people = {_identity(row): row for row in rows}.values()
    unbeaten, watch = [], []
    for row in people:
        if not row['wins']:
            continue
        schedule = row.get('schedule')
        known = _number(schedule)
        seed = row.get('seed_record') or ''
        loss_free = not seed or re.fullmatch(r'[0-9]+-0-[0-9]+', seed)
        if known and loss_free and row['losses'] == 0 and not any(f.get('result') == 'L' for f in _history(row)):
            unbeaten.append(row)
        if row.get('rank') is None or row['rank'] > 10:
            if wins := _notable_wins(row):
                watch.append(((-wins, not known, -schedule if known else 0, row['name'].casefold()), row))
    unbeaten.sort(key=lambda row: (-row['schedule'], -row['wins'], row['name'].casefold()))
    watch.sort(key=lambda item: item[0])
    return dict(states=_states(people), unbeaten=unbeaten, watch=[row for _, row in watch])

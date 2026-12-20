"""Dated opponent histories and non-backtracking strength-of-schedule estimates."""
from collections import Counter, defaultdict
from datetime import date
from math import log10
import re

from divisions import division_for
from nationwide_store import STATES


REVERSE = {'W': 'L', 'L': 'W', 'D': 'D'}
TALLY = re.compile(r'\d{1,3}-\d{1,3}-\d{1,3}')


def _counts(record):
    if isinstance(record, str) and TALLY.fullmatch(record):
        return Counter(dict(zip('WLD', map(int, record.split('-')))))
    return Counter()


def baseline(tally):
    wins, losses, draws = (tally[k] for k in 'WLD')
    difference = 400 * log10((wins + draws / 2 + 2) / (losses + draws / 2 + 2))
    return 1500 + max(-300, min(300, difference))


def init_history(person, evidence, before):
    """Merge dated facts once. A tracked result takes priority over either profile."""
    if not evidence or person['level'] == 'unknown':
        return
    history = person['history']
    occupied = {b['date'] for b in history}
    new = {}
    for b in evidence.get('bouts', []):
        day = b.get('date')
        if (not isinstance(day, str) or not day < before or day in occupied or b.get('result') not in REVERSE
                or (b.get('sport'), b.get('level')) != (person['sport'], person['level'])
                or not b.get('opponent_id') or b['opponent_id'] == person.get('profile')
                or b['opponent_id'] in person.get('aliases', ())
                or not b.get('opponent') or not b.get('url', '').startswith('https://')):
            continue
        try:
            if date.fromisoformat(day).isoformat() != day:
                continue
        except ValueError:
            continue
        # Same-day tournaments require a distinct, linked opponent for each result.
        key = day, b['opponent_id']
        if new.setdefault(key, b) != b:
            new[key] = None
    for bout in new.values():
        if not bout:
            continue
        entry = {k: bout[k] for k in ('date', 'opponent_id', 'opponent', 'opponent_path', 'result', 'url',
                                      'state', 'weight_class', 'opponent_record') if bout.get(k)}
        entry['backfill'] = True
        history.append(entry)
        person['total'] += 1
        person[{'W': 'wins', 'L': 'losses', 'D': 'draws'}[entry['result']]] += 1
        person['history_count'] += 1
    if evidence.get('url'):
        person['history_url'] = evidence['url']
    for field in ('tap_url', 'profile_name', 'tap_name'):
        if evidence.get(field):
            person[field] = evidence[field]
    if any(new.values()):
        history.sort(key=lambda b: b['date'])
        if history[-1]['date'] > person.get('last_seen', ''):
            end = history[-1]
            person.update(last_seen=end['date'], source_url=end['url'],
                          last_state=end.get('state', ''), weight_class=end.get('weight_class', ''))
        # The opening W-L-D may cover only part of a longer history. Never
        # add bouts already accounted for in that tally to the starting rating.
        known = _counts(person.get('seed_record'))
        facts = Counter(b['result'] for b in history if b.get('backfill') and b['date'] < person['first_seen'])
        person['before_first'] = facts.total()
        later = Counter(b['result'] for b in history if b.get('backfill') and b['date'] >= person['first_seen'])
        initial = baseline((known if facts <= known else facts) + later)
        person['form'] += initial - person.get('initial', 1500.)
        person['initial'] = initial


def _network(fighters, identities):
    """Build one edge per date and pair. Two profiles can describe the same bout."""
    games, seeds = {}, {}
    def seed(ident, day, record, priority):
        if not record or not TALLY.fullmatch(record):
            return
        if (day, priority) > seeds.get(ident, ('', 0))[:2]:
            seeds[ident] = day, priority, _counts(record)

    for ident, f in fighters.items():
        pool = f['sport'] + '/' + f['level'] + '/'
        seed(ident, f['first_seen'], f.get('seed_record'), 2)
        for b in f['history']:
            if b.get('opponent_key'):
                other = b['opponent_key']
            else:
                profile = pool + b['opponent_id']
                other = identities.get(profile, profile)
            if ident == other:
                continue
            day, result = b['date'], b['result']
            seed(other, day, b.get('opponent_record'), 1)
            a, z = sorted((ident, other))
            verdict = result if a == ident else REVERSE[result]
            key = day, a, z
            priority = 0 if b.get('backfill') else 1
            state = b.get('state') if b.get('state') in STATES else ''
            old = games.get(key)
            if old is None or priority > old[0]:
                games[key] = priority, verdict, state
            elif priority == old[0]:
                games[key] = priority, verdict if old[1] == verdict else '', old[2] or state

    graph, tallies, venues = defaultdict(dict), defaultdict(Counter), defaultdict(set)
    earlier = defaultdict(Counter)
    for (day, a, z), (_, outcome, state) in games.items():
        if not outcome:
            continue
        for first, second, result in ((a, z, outcome), (z, a, REVERSE[outcome])):
            graph[first].setdefault(second, Counter())[result] += 1
            tallies[first][result] += 1
            if first in seeds and day < seeds[first][0]:
                earlier[first][result] += 1
            if state:
                venues[first].add(state)
    for ident, (_, _, tally) in seeds.items():
        # An inconsistent partial tally cannot establish extra wins.
        if earlier[ident] <= tally:
            tallies[ident].update(tally - earlier[ident])
    return graph, tallies, venues


def revalue(fighters, identities, opponents=None):
    """Revisit earlier results when an opponent fights again, including inactive fighters.

    Messages a -> b exclude all a vs b results. A win cannot make itself worth
    less just by adding a loss to the other corner. Propagate two more steps to
    incorporate common opponents, with progressively smaller weight.
    """
    graph, tallies, venues = _network((opponents or {}) | fighters, identities)
    direct, routes, evidence = {}, {}, {}
    for first, rivals in graph.items():
        for second, head_to_head in rivals.items():
            counts = tallies[first] - head_to_head
            direct[first, second] = baseline(counts)
            evidence[first, second] = bool(counts)
            routes[first, second] = venues[first].copy()
    messages = direct
    for _ in range(2):
        adjusted, paths = {}, {}
        for first, rivals in graph.items():
            total = sum(messages[other, first] - 1500 for other in rivals)
            for second in rivals:
                siblings = len(rivals) - 1
                residual = (total - (messages[second, first] - 1500)) / siblings if siblings else 0
                adjusted[first, second] = direct[first, second] + .4 * residual
                paths[first, second] = venues[first].union(*(routes[o, first] for o in rivals if o != second))
        messages, routes = adjusted, paths

    for ident, person in fighters.items():
        rivals = graph.get(ident, {})
        known = sum(evidence[other, ident] for other in rivals)
        # One vote per distinct opponent. Unknown prior opposition stays neutral.
        average = sum(messages[o, ident] for o in rivals) / len(rivals) if rivals else 1500.
        person['schedule'] = round(average, 2) if known else None
        person['rated_opponents'] = known
        person['rating'] = round(person['form'] + .4 * (average - 1500), 5)
        person['division'] = division_for(person['sport'], person.get('weight_class', ''))
        location = person.get('last_state')
        links = {o: routes[o, ident] for o in rivals}
        person['linked_states'] = sorted(venues[ident].union(*links.values()))
        crossings = sum(bool(states - {location}) for states in links.values()) if location else 0
        high = person['total'] >= 6 and len(rivals) >= 4 and known >= 3 and crossings >= 2
        medium = person['total'] >= 3 and len(rivals) >= 2 and known >= 1
        person['confidence'] = 'High' if high else 'Medium' if medium else 'Low'


def qualified(person):
    return person['total'] >= 3 and person['level'] in ('pro', 'amateur') and bool(person.get('division'))

"""Competitive balance, measured from information available before each fight."""
from collections import defaultdict
from itertools import groupby
from math import log10
import re
from unicodedata import normalize


CURVE = ((.5, 100), (.55, 95), (.6, 85), (.7, 60), (.8, 30), (.9, 10), (.95, 0))
DRAW = re.compile(r'\bdraw\b', re.I)


def key(text):
    return ' '.join(re.findall(r'[^\W_]+', ''.join(
        c for c in normalize('NFKD', text.casefold()) if not 0x300 <= ord(c) <= 0x36f)))


def balance(probability):
    """Interpolate the published even-money to mismatch scale."""
    favorite = max(probability, 1 - probability)
    for (a, high), (b, low) in zip(CURVE, CURVE[1:]):
        if favorite <= b:
            return high + (low - high) * (favorite - a) / (b - a)
    return 0


def record_prior(record):
    # Smooth verified W-L-D records with two wins and two losses. A missing
    # record is different from an explicit debut. Neither starts at zero Elo.
    if not isinstance(record, str) or not re.fullmatch(r'\d{1,3}-\d{1,3}-\d{1,3}', record):
        return 1500., None
    wins, losses, draws = map(int, record.split('-'))
    difference = 400 * log10((wins + draws / 2 + 2) / (losses + draws / 2 + 2))
    return 1500 + max(-300, min(300, difference)), wins + losses + draws


def closeness(bout):
    """Return None when the result tells us too little about the contest."""
    method = bout['method'].casefold()
    if DRAW.search(method):
        return 1.
    if 'decision' not in method:
        return None
    scores = bout.get('scores')
    if (isinstance(scores, list) and len(scores) == 3
            and all(isinstance(pair, (list, tuple)) and len(pair) == 2
                    and all(type(n) is int and 0 < n <= 120 for n in pair) for pair in scores)):
        # A one-point margin is close even on a three-round card. Scale
        # larger gaps to the length of the fight when it is known.
        rounds = bout.get('round') or max(max(pair) for pair in scores) / 10
        return sum(max(0, 1 - max(0, abs(a - b) - 1) / max(1, rounds - 1))
                   for a, b in scores) / 3
    if re.search(r'\b(split|majority) decision\b', method):
        return .8
    return None


def _measure(bout, red, blue):
    """red and blue are the reported winner and opponent, or either side of a draw."""
    first, second = red['rating'], blue['rating']
    p = 1 / (1 + 10 ** ((second - first) / 400))
    experience = [r['total'] + (r['prior'] or 0) for r in (red, blue)]
    known = all(r['total'] or r['prior'] is not None for r in (red, blue))
    # Established opponents carry more weight. No matchup credit for two
    # unknowns simply because their default Elo happens to be identical.
    trust = min(1, min(experience) / 3) if known else 0
    quality = strength = .5
    if known:
        gap = max(experience) - min(experience) if all(r['prior'] is not None for r in (red, blue)) else 0
        # A verified rookie against a veteran deserves scrutiny, even with
        # equal ratings. Missing history by itself never triggers this rule.
        mismatch = min(1, max(0, gap - 3) / 10) * max(0, 1 - min(experience) / 5)
        quality += trust * (balance(p) / 100 - .5)
        quality *= 1 - .75 * mismatch
        joint = .65 * min(first, second) + .35 * max(first, second)
        strength += trust * (max(0, min(1, (joint - 1200) / 600)) - .5)
    draw = bool(DRAW.search(bout['method']))
    upset = max(0, min(1, (.4 - p) / .3)) if trust == 1 and not draw else 0
    close = closeness(bout)
    return dict(match=quality, strength=strength, contest=close, upset=upset,
                probability=round(p, 5) if trust == 1 else None,
                compared=bool(trust), draw=draw), (.5 if draw else 1) - p


def score(bouts):
    """Three neutral observations temper small samples. No finish-based bonus."""
    n = len(bouts)
    def average(metric):
        values = [b['assessment'][metric] for b in bouts]
        return (1.5 + sum(.5 if v is None else v for v in values)) / (n + 3)
    marks = dict(matchmaking=35 * average('match'), strength=25 * average('strength'),
                 competition=25 * average('contest'), upset=10 * max(b['assessment']['upset'] for b in bouts),
                 activity=min(20, n) / 4)
    return dict(score=round(sum(marks.values()), 2), marks={k: round(v, 2) for k, v in marks.items()},
                compared=sum(b['assessment']['compared'] for b in bouts),
                judged=sum(b['assessment']['contest'] is not None for b in bouts))


def _participant(card, bout, side, fighters, names, identities):
    sport = bout.get('sport', card.get('sport', 'mma'))
    level = bout.get('level') or card.get('level')
    if level not in ('pro', 'amateur'):
        level = 'unknown'
    pool = f'{sport}/{level}/'
    name = bout[side]
    label = pool + key(name)
    identifier = bout.get(side + '_id')
    # Never merge distinct profile IDs just because they share a name.
    # A name-only observation can follow one unambiguous in-state identity.
    ident = identities.get(pool + identifier) if identifier else None
    if not ident:
        matches = [k for k in names[label] if card['state'] in fighters[k]['states']]
        if len(matches) == 1 and (not identifier or not fighters[matches[0]].get('profile')):
            ident = matches[0]
        elif identifier:
            ident = pool + identifier
        elif matches:
            # Several profiles share this name. Keep this observation separate
            # even if an older name-only entry acquired a profile later.
            ident = '/'.join((label, card['state'], card['date'], card['url']))
        else:
            ident = label + '/' + card['state']
    if ident not in fighters:
        rating, prior = record_prior(bout.get(side + '_record'))
        fighters[ident] = dict(name=name, sport=sport, level=level, rating=rating, prior=prior, total=0,
                               wins=0, losses=0, draws=0, first_seen=card['date'], states=[], weight_class='')
    person = fighters[ident]
    names[label].add(ident)
    if identifier:
        identities[pool + identifier] = ident
        person['profile'] = identifier
    if card['state'] not in person['states']:
        person['states'].append(card['state'])
    return ident


def rate_week(cards, history=None):
    """Produce assessed copies and cumulative rows for just the people active this week."""
    history = history or {}
    prior = history.get('fighters', {})
    fighters = {k: dict(v, states=list(v['states'])) for k, v in prior.items()}
    names, identities = defaultdict(set), {}
    for ident, fighter in fighters.items():
        pool = fighter['sport'] + '/' + fighter['level'] + '/'
        names[pool + key(fighter['name'])].add(ident)
        if fighter.get('profile'):
            identities[pool + fighter['profile']] = ident
    active = {}
    promoters = {}
    cards = sorted((dict(c, bouts=[dict(b) for b in c['bouts']]) for c in cards),
                   key=lambda c: (c['date'], c['url']))
    for day, rows in groupby(cards, key=lambda c: c['date']):
        updates = []
        for card in rows:
            for bout in card['bouts']:
                ids = [_participant(card, bout, side, fighters, names, identities) for side in ('winner', 'loser')]
                if ids[0] == ids[1]:
                    raise ValueError('The same fighter profile appears in both corners')
                assessment, residual = _measure(bout, *(fighters[i] for i in ids))
                bout['assessment'] = assessment
                for ident, delta, outcome in zip(ids, (residual, -residual), ('wins', 'losses')):
                    updates.append((ident, delta, 'draws' if assessment['draw'] else outcome, card, bout))
            card['competition'] = score(card['bouts'])
            promoter = (card.get('promoter') or '').strip()
            if key(promoter) not in ('', 'unknown', 'tbd', 'tba', 'pending'):
                ident = key(promoter)
                old = history.get('promoters', {}).get(ident)
                row = promoters.setdefault(ident, dict(old) if old else dict(
                    name=promoter, cards=0, total=0, points=0., first_seen=day))
                row['cards'] += 1
                row['total'] += len(card['bouts'])
                row['points'] += card['competition']['score']
                row.update(score=round(row['points'] / row['cards'], 2), last_seen=day, source_url=card['url'])
        # Every bout on a date uses the same opening ratings. Avoid leakage
        # from a later result when the order of a doubleheader is unknown.
        for ident, delta, outcome, card, bout in updates:
            person = fighters[ident]
            person['rating'] = round(person['rating'] + delta * 32, 5)
            person['total'] += 1
            person[outcome] += 1
            person.update(last_seen=day, source_url=card['url'])
            division = bout.get('weight_class')
            if division:
                person['weight_class'] = division
            active[ident] = person
    return cards, dict(fighters=active, promoters=promoters)

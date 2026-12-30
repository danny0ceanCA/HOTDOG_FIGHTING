"""The Monday Finish. Rank a completed week of regional MMA results by host state."""
from collections import defaultdict
from datetime import timedelta
import re
from unicodedata import normalize

from competition import key, rate_week, score
from editorial_style import needs_edit
from mma_discovery import candidate_url, comparable
from nationwide_store import STATES
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_polls import matchup_for


PUBLIC_SPORT = 'mma'
DETAIL = r"(?: \([\w.,/'’ -]{1,85}\))?"
FINISH = re.compile(r'(?:KO(?:/TKO)?|TKO(?:/RSC)?|(?:technical )?(?:knockout|submission)|RSC|retirement|RTD)'
                    + DETAIL, re.I)
DECISION = re.compile(r'(?:(?:unanimous |majority |split |technical )?(?:decision|draw)|disqualification|DQ|no contest|NC)'
                      + DETAIL, re.I)
EXCLUDED = re.compile(r"\b(?:ufc|pfl|one championship|one fight night|one friday fights|bellator|national championships?"
                      r"|ultimate fighting championship|professional fighters league|dana white['’]s contender series)\b", re.I)
# Combat Registry labels Gamebred FC's bare-knuckle shows as MMA.
BARE_KNUCKLE = re.compile(r'\b(?:BKFC|bare[\s‐‑–—-]*knuckles?|'
                          r'gamebred[\s-]+(?:F\.?C|fighting\s+championships?))(?=\b|\d)', re.I)
PRIORITY = {'commission': 0, 'promoter': 1}
NO_CONTEST = re.compile(r'\b(?:no contest|nc)\b', re.I)


def is_bare_knuckle(record):
    """Calendar cards use name, while result sheets use event."""
    return any(BARE_KNUCKLE.search(record.get(key) or '') for key in ('name', 'event', 'promoter', 'sport_label'))


def seconds(bout):
    clock = bout.get('time') or ''
    if not isinstance(clock, str) or not re.fullmatch(r'(?:0?[0-9]:[0-5]\d|10:00)', clock):
        return None
    minutes, sec = map(int, clock.split(':'))
    return minutes * 60 + sec


def provisional_count(sheet):
    """Only structured listings establish the denominator. Never infer it from a recap."""
    listed = sheet.get('listed_count')
    if sheet.get('complete') is not False or type(listed) is not int or listed < 3:
        return 0
    mma = [b for b in sheet.get('bouts', ()) if b.get('sport', sheet.get('sport', 'mma')) == 'mma']
    verified = sum(not NO_CONTEST.search(b.get('method', '')) for b in mma)
    if len(mma) > listed or verified < 3 or 2 * verified < listed:
        return 0
    return verified


def eligible_sheet(sheet, end):
    """Validate every reported bout, even when the card qualifies provisionally."""
    if (sheet.get('state') not in STATES or not sheet.get('event') or EXCLUDED.search(sheet['event'])
            or EXCLUDED.search(sheet.get('promoter') or '')
            or is_bare_knuckle(sheet)
            or not sheet.get('source') or not candidate_url(sheet.get('url', ''))[0]
            or not sheet.get('bouts') or (sheet.get('complete') is not True and not provisional_count(sheet))
            or not (end - timedelta(days=6)).isoformat() <= sheet.get('date', '') <= end.isoformat()):
        return False
    pairs = set()
    for bout in sheet['bouts']:
        method = bout.get('method', '')
        pair = tuple(sorted(comparable(bout.get(k, '')) for k in ('winner', 'loser')))
        if (not matchup_for(bout.get('winner'), bout.get('loser')) or pair[0] == pair[1] or pair in pairs
                or key(bout['winner']) == key(bout['loser'])
                or (bout.get('winner_id') and bout['winner_id'] == bout.get('loser_id'))
                or (bout.get('round') is not None and (type(bout['round']) is not int or not 1 <= bout['round'] <= 12))
                or (bout.get('time') and seconds(bout) is None)
                or not (FINISH.fullmatch(method) or DECISION.fullmatch(method))):
            return False
        pairs.add(pair)
    return True


def fighter_key(name):
    # Commission spellings often omit accents, periods and apostrophes.
    return ''.join(ch for ch in normalize('NFKD', name.casefold()) if ch.isalnum())


def _with_evidence(bout, sheet, others):
    """Keep the ruling. Borrow only corroborated details of the exact pairing."""
    sides = ('winner', 'loser')
    pair = [fighter_key(bout[side]) for side in sides]
    sport = bout.get('sport', sheet.get('sport', 'mma'))
    level = bout.get('level') or sheet.get('level')
    matches = []
    for other in others:
        for b in other['bouts']:
            names = [fighter_key(b[side]) for side in sides]
            if (sorted(names) != sorted(pair) or sport != b.get('sport', other.get('sport', 'mma'))
                    or (level and (b.get('level') or other.get('level') or level) != level)):
                continue
            info = dict(level=b.get('level') or other.get('level'), weight_class=b.get('weight_class'))
            for side, name in zip(sides, pair):
                source = sides[names.index(name)]
                for suffix in ('_id', '_path', '_record', '_record_url'):
                    info[side + suffix] = b.get(source + suffix)
            matches.append(info)
    # A conflicting profile or classification makes the join ambiguous.
    extra = {}
    for info in matches:
        for field, value in info.items():
            if not value:
                continue
            if (bout.get(field) or extra.get(field) or value) != value:
                return bout
            extra[field] = value
    merged = {**extra, **bout}
    if merged.get('winner_id') and merged['winner_id'] == merged.get('loser_id'):
        return bout
    return merged


def preferred_sheet(copies):
    # A commission ruling supersedes a conflicting listing even when that listing
    # has more bouts. Keep the event page link when a PDF provides the results.
    best = min(copies, key=lambda c: (PRIORITY.get(c.get('authority'), 2), not c['complete'],
                                     -len(c['bouts']), c['url']))
    others = [c for c in copies if c is not best and c['state'] == best['state'] and c['date'] == best['date']]
    if others:
        best = dict(best, bouts=[_with_evidence(b, best, others) for b in best['bouts']])
        promoters = {c['promoter'] for c in others if c.get('promoter')}
        if len(promoters) == 1 and not best.get('promoter'):
            best['promoter'] = promoters.pop()
    if not best.get('slug'):
        slugs = {REGIONAL_EVENT_ALIASES.get(c['slug'], c['slug']) for c in copies if c.get('slug')}
        if len(slugs) == 1:
            best = dict(best, slug=slugs.pop())
    return best


def results_for_week(sheets, end):
    """Use each show once, even if more than one calendar provided a listing."""
    groups = []
    for sheet in sheets:
        if not eligible_sheet(sheet, end):
            continue
        slug = sheet.get('slug', '')
        identities = {('url', sheet['url'])}
        title = comparable(sheet['event'])
        if slug:
            identities.add(('slug', REGIONAL_EVENT_ALIASES.get(slug, slug)))
        eligible = [b for b in sheet['bouts'] if b.get('sport', sheet.get('sport', 'mma')) in ('mma', 'boxing')]
        if not eligible:
            continue
        # A ruling of no contest must still identify the earlier reported win.
        for b in eligible:
            pair = sorted(fighter_key(b[k]) for k in ('winner', 'loser'))
            identities.add(('pair', sheet['state'], sheet['date'], *pair))
            # Separate shows in a doubleheader can share even the venue and
            # promoter name. Require a fighter in common to match by title.
            if title:
                identities.update(('title', sheet['state'], sheet['date'], title, name) for name in pair)
        bouts = [b for b in eligible if not NO_CONTEST.search(b['method'])]
        if not sheet['complete']:
            # An incomplete MMA listing cannot establish private boxing results.
            bouts = [b for b in bouts if b.get('sport', sheet.get('sport', 'mma')) == 'mma']
            sheet = dict(sheet, provisional=True, verified_count=len(bouts))
        # A third listing can connect two otherwise unrelated copies of a show.
        group = [dict(sheet, bouts=bouts, finishes=sum(bool(FINISH.fullmatch(b['method'])) for b in bouts))]
        for keys, copies in groups[:]:
            if not keys.isdisjoint(identities):
                groups.remove((keys, copies))
                identities.update(keys)
                group.extend(copies)
        groups.append((identities, group))
    for _, copies in groups:
        best = preferred_sheet(copies)
        if best['bouts']:
            yield best


def opening_time(b):
    # A zero on an unfilled result sheet is not an instant knockout.
    return (seconds(b) or 999) if b.get('round') == 1 else 999


def duration(n):
    return f"{n} second" if n == 1 else f"{n} seconds"


def clock_copy(bout):
    rnd, clock = bout.get('round'), bout.get('time')
    if not rnd:
        return ''
    if rnd == 1 and opening_time(bout) < 60:
        return f" in {duration(opening_time(bout))}"
    if clock and seconds(bout):
        return f" at {clock} of round {rnd}"
    return f" in round {rnd}"


def result_line(bout):
    method = bout['method']
    if 'draw' in method.lower():
        return f"{bout['winner']} and {bout['loser']} fought to a {method.lower()}."
    if 'decision' in method.lower():
        return f"{bout['winner']} beat {bout['loser']} by {method.lower()}."
    action = 'beat'
    detail = ' by ' + method
    if method.lower().startswith('submission'):
        action = 'submitted'
        technique = re.fullmatch(r'Submission \((.+)\)', method, re.I)
        detail = ''
        if technique:
            hold = technique[1].lower()
            detail = (' with an ' if hold[0] in 'aeiou' else ' with a ') + hold
    elif method.upper() == 'KO':
        action, detail = 'knocked out', ''
    elif method.upper().startswith('TKO'):
        action, detail = 'stopped', ''
    return f"{bout['winner']} {action} {bout['loser']}{detail}{clock_copy(bout)}."


def _rank(cards):
    """Keep both sports in the worker, but score only MMA for the public issue."""
    by_state = defaultdict(list)
    for card in cards:
        bouts = [b for b in card['bouts'] if b.get('sport', card.get('sport', 'mma')) == PUBLIC_SPORT]
        if not bouts:
            continue
        # A mixed bill has its own MMA score, including for the weekly awards.
        # Leave the original card and the private promoter history intact.
        show = dict(card, sport=PUBLIC_SPORT, bouts=bouts, competition=score(bouts),
                    finishes=sum(bool(FINISH.fullmatch(b['method'])) for b in bouts))
        by_state[card['state']].append(show)
    rows = []
    for code, shows in by_state.items():
        bouts = [dict(b, card=i) for i, c in enumerate(shows) for b in c['bouts']]
        if len(bouts) < 3:
            continue
        stops = [b for b in bouts if FINISH.fullmatch(b['method'])]
        rows.append(dict(code=code, name=STATES[code], cards=shows, total=len(bouts), finishes=len(stops),
                         quickest=min(stops, key=opening_time, default=None), **score(bouts)))
    rows.sort(key=lambda r: (-r['score'], -r['marks']['matchmaking'], -r['marks']['competition'],
                             -r['total'], r['name']))
    for i, row in enumerate(rows, 1):
        row['rank'] = i
    return rows


def ranking(sheets, end, history=None):
    cards, _ = rate_week(results_for_week(sheets, end), history)
    return _rank(cards)


def _highlight(bout):
    a = bout['assessment']
    return (a['upset'], a['contest'] if a['contest'] is not None else .5,
            a['match'], a['strength'])


def dispatch(row):
    card, bout = max(((c, b) for c in row['cards'] for b in c['bouts']), key=lambda pair: _highlight(pair[1]))
    a = bout['assessment']
    lines = [result_line(bout)]
    if a['upset']:
        lines.append(f"Our pre-fight ratings gave {bout['winner']} a {a['probability']:.0%} chance.")
    elif a['contest'] is not None and bout.get('scores'):
        totals = ', '.join(f'{a}–{b}' for a, b in bout['scores'])
        lines.append(f"The judges turned in {totals}.")
    elif a['probability'] is not None and a['match'] >= .95:
        lines.append("Our ratings had the two within five percentage points of even.")
    else:
        other = [b for b in card['bouts'] if b is not bout]
        if other:
            lines.append(result_line(max(other, key=_highlight)))
    return card['event'], ' '.join(lines)


def _awards(cards):
    awards = []
    pairs = [(card, b) for card in cards for b in card['bouts']]

    def pick(label, eligible, metric):
        selected = max(((c, b) for c, b in pairs if eligible(b)), key=lambda item: metric(item[1]), default=None)
        if selected:
            card, bout = selected
            name = bout['winner']
            if label == 'Fight of the week':
                name += ' vs. ' + bout['loser']
            why = f"At {card['event']}, {result_line(bout)}"
            if label == 'Upset of the week':
                why += f" Our pre-fight estimate was {bout['assessment']['probability']:.0%}."
            awards.append([label, name, why])

    pick('Fight of the week', lambda b: (b['assessment']['contest'] or 0) >= .8, _highlight)
    pick('Fighter of the week', lambda b: not b['assessment']['draw'] and b['assessment']['probability'] is not None,
         lambda b: b['assessment']['strength'] - b['assessment']['probability'])
    pick('Upset of the week', lambda b: b['assessment']['upset'] > 0, lambda b: b['assessment']['upset'])
    for label, pattern in [('Knockout', r'(?:KO|knockout)\b'), ('Submission', r'(?:technical )?submission\b')]:
        pick(label + ' of the week', lambda b: re.match(pattern, b['method'], re.I), _highlight)
    show = max((c for c in cards if c.get('promoter') and c['competition']['compared'] >= 3),
               key=lambda c: c['competition']['marks']['matchmaking'], default=None)
    if show:
        pair = max((b for b in show['bouts'] if b['assessment']['compared']),
                   key=lambda b: b['assessment']['match'])
        awards.append(['Matchmaker of the week', show['promoter'],
                       f"At {show['event']}, {result_line(pair)}"])
    return awards


def competition_edition(cards, end, copy=None):
    ranked = _rank(cards)
    if not ranked:
        return None
    copy = copy or {}
    for row in ranked[:10]:
        heading, body = copy.get('states', {}).get(row['code']) or dispatch(row)
        if needs_edit(heading, body):
            bout = max((b for c in row['cards'] for b in c['bouts']), key=_highlight)
            heading, body = row['name'], result_line(bout)
        row['heading'], row['body'] = heading, body
    lead = ranked[0]
    headline = f"{lead['name']} takes first in the regional MMA rankings"
    intro = f"{lead['name']} put up {lead['score']:.2f} points across {lead['total']} fights."
    if len(ranked) > 1:
        second = ranked[1]
        margin = lead['score'] - second['score']
        if not margin:
            intro += f" {second['name']} finished on the same score and lost the tiebreak."
        else:
            intro += f" {second['name']} was {margin:.2f} points back."
        if margin and margin <= 2:
            headline = f"{lead['name']} edges {second['name']} by {margin:.2f} points"
    awards = copy.get('awards') or _awards([c for r in ranked for c in r['cards']])
    awards = [award for award in awards if not needs_edit(*award)]
    if needs_edit(copy.get('headline', ''), *copy.get('intro', [])):
        return _issue(ranked, end, headline, [intro], awards, 'competition')
    return _issue(ranked, end, copy.get('headline', headline), copy.get('intro', [intro]), awards, 'competition')


def _issue(ranked, end, headline, intro, awards, formula):
    issue = dict(end=end.isoformat(), start=(end - timedelta(days=6)).isoformat(), formula=formula, sport=PUBLIC_SPORT,
                headline=headline, intro=intro, rows=ranked[:10], others=ranked[10:], awards=awards,
                states=len(ranked), cards=sum(len(r['cards']) for r in ranked),
                total=sum(r['total'] for r in ranked), finishes=sum(r['finishes'] for r in ranked))
    if any(card.get('provisional') for row in ranked for card in row['cards']):
        issue['provisional'] = True
    return issue


def edition(sheets, end, copy=None):
    return competition_edition(rate_week(results_for_week(sheets, end))[0], end, copy)


def weekly_points(issue):
    """Season points earned by this week's top ten, separate from fight scores."""
    return {row['code']: 11 - row['rank'] for row in issue['rows']}


def standings(issues):
    """Award 10–1 points by place, once per published week, within the Sunday calendar year."""
    points = defaultdict(int)
    for issue in issues:
        for code, earned in weekly_points(issue).items():
            points[code] += earned
    return sorted(((STATES[k], n) for k, n in points.items()), key=lambda row: (-row[1], row[0]))

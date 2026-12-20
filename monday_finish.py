"""The Monday Finish. Rank a completed week of regional fight results by host state."""
from collections import defaultdict
from datetime import timedelta
import re
from unicodedata import normalize

from mma_discovery import candidate_url, comparable
from nationwide_store import STATES
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_polls import matchup_for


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


def is_bare_knuckle(record):
    """Calendar cards use name, while result sheets use event."""
    return any(BARE_KNUCKLE.search(record.get(key) or '') for key in ('name', 'event', 'promoter', 'sport_label'))


def seconds(bout):
    clock = bout.get('time') or ''
    if not isinstance(clock, str) or not re.fullmatch(r'(?:0?[0-9]:[0-5]\d|10:00)', clock):
        return None
    minutes, sec = map(int, clock.split(':'))
    return minutes * 60 + sec


def eligible_sheet(sheet, end):
    """Require a full result sheet. A highlight-only list can't establish a finish rate."""
    if (sheet.get('state') not in STATES or not sheet.get('event') or EXCLUDED.search(sheet['event'])
            or EXCLUDED.search(sheet.get('promoter') or '')
            or is_bare_knuckle(sheet)
            or not sheet.get('source') or not candidate_url(sheet.get('url', ''))[0]
            or sheet.get('complete') is not True or not sheet.get('bouts')
            or not (end - timedelta(days=6)).isoformat() <= sheet.get('date', '') <= end.isoformat()):
        return False
    pairs = set()
    for bout in sheet['bouts']:
        method = bout.get('method', '')
        pair = tuple(sorted(comparable(bout.get(k, '')) for k in ('winner', 'loser')))
        if (not matchup_for(bout.get('winner'), bout.get('loser')) or pair[0] == pair[1] or pair in pairs
                or (bout.get('round') is not None and (type(bout['round']) is not int or not 1 <= bout['round'] <= 12))
                or (bout.get('time') and seconds(bout) is None)
                or not (FINISH.fullmatch(method) or DECISION.fullmatch(method))):
            return False
        pairs.add(pair)
    return True


def fighter_key(name):
    # Commission spellings often omit accents, periods and apostrophes.
    return ''.join(ch for ch in normalize('NFKD', name.casefold()) if ch.isalnum())


def preferred_sheet(copies):
    # A commission ruling supersedes a conflicting listing even when that listing
    # has more bouts. Keep the event page link when a PDF provides the results.
    best = min(copies, key=lambda c: (PRIORITY.get(c.get('authority'), 2), -len(c['bouts']), c['url']))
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
        eligible = [b for b in sheet['bouts'] if b.get('sport', 'mma') in ('mma', 'boxing')]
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
        bouts = [b for b in eligible if not re.search(r'\b(?:no contest|nc)\b', b['method'], re.I)]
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


def score_state(code, cards):
    bouts = [dict(b, card=i) for i, card in enumerate(cards) for b in card['bouts']]
    stops = [b for b in bouts if FINISH.fullmatch(b['method'])]
    if not stops or len(bouts) < 3:
        return None
    quickest = min(stops, key=opening_time)
    quick = opening_time(quickest)
    close = sum(bool(re.search(r'\b(split|majority) decision\b', b['method'], re.I)) for b in bouts)
    late = sum((b.get('round') or 0) >= 3 for b in stops)
    # The same public formula applies to every state. Unknown times earn no speed credit.
    marks = {
        'finishes': 7 * (min(3, len(stops)) + int(quick <= 60) + int(any((b.get('round') or 0) > 1 for b in stops))),
        'rate': 25 * len(stops) / len(bouts),
        'standout': 20 * max(0, 180 - quick) / 180,
        'depth': 5 * min(3, close + late),
        'volume': min(20, len(bouts)) / 4,
    }
    return dict(code=code, name=STATES[code], score=round(sum(marks.values()), 2),
                marks={k: round(v, 2) for k, v in marks.items()}, total=len(bouts), finishes=len(stops),
                rate=round(100 * len(stops) / len(bouts), 1), quickest=quickest, cards=cards)


def ranking(sheets, end):
    by_state = defaultdict(list)
    for card in results_for_week(sheets, end):
        by_state[card['state']].append(card)
    ranked = [row for code, cards in by_state.items() if (row := score_state(code, cards))]
    ranked.sort(key=lambda r: (-r['score'], -r['rate'], -r['finishes'], r['name']))
    for i, row in enumerate(ranked, 1):
        row['rank'] = i
    return ranked


def duration(n):
    return f"{n} second" if n == 1 else f"{n} seconds"


def finish_count(n):
    return 'one finish' if n == 1 else f'{n} finishes'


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


def dispatch(row):
    """Use the official result verbatim when the reporting doesn't support a longer anecdote."""
    first = row['quickest']
    show = row['cards'][first['card']]
    others = [b for b in show['bouts'] if b['winner'] != first['winner'] and FINISH.fullmatch(b['method'])]
    lines = [result_line(first)]
    if others:
        second = min(others, key=opening_time)
        if max(opening_time(first), opening_time(second)) <= 60:
            lines.append(f"{second['winner']} needed {duration(opening_time(second))} on the same card against {second['loser']}.")
        else:
            lines.append(result_line(second))
    return show['event'], ' '.join(lines)


def edition(sheets, end, copy=None):
    ranked = ranking(sheets, end)
    if not ranked:
        return None
    copy = copy or {}
    top = ranked[:10]
    for row in top:
        row['heading'], row['body'] = copy.get('states', {}).get(row['code']) or dispatch(row)
    lead = top[0]
    first = min(ranked, key=lambda r: opening_time(r['quickest']))
    show = max((c for r in ranked for c in r['cards']), key=lambda c: (c['finishes'], c['event']))
    fighter = first['quickest']
    awards = list(copy.get('awards', []))
    if not awards:
        if opening_time(fighter) < 999:
            event = first['cards'][fighter['card']]['event']
            awards.append(['Fighter of the week', fighter['winner'],
                           f"The quickest timed first-round finish came at {event}. {result_line(fighter)}"])
        awards.append(['Promotion of the week', show.get('promoter') or show['event'],
                       f"{show['finishes']} of {len(show['bouts'])} fights ended inside the distance at {show['event']}."])
    headline = f"{lead['name']} takes first with {finish_count(lead['finishes'])} in {lead['total']} fights"
    if opening_time(fighter) <= 60:
        headline = f"{duration(opening_time(fighter))} for {fighter['winner']}, first place for {lead['name']}"
    if lead['total'] == lead['finishes']:
        intro = f"All {lead['total']} fights we counted in {lead['name']} ended early."
    else:
        intro = (f"{lead['name']} had {finish_count(lead['finishes'])} in {lead['total']} fights, "
                 f"good for {lead['score']:.2f} points.")
    if len(ranked) > 1:
        second = ranked[1]
        margin = lead['score'] - second['score']
        if 0 < margin <= 2:
            intro += f" That put {lead['name']} just {margin:.2f} points ahead of {second['name']}."
        else:
            intro += f" {second['name']} took second with {finish_count(second['finishes'])}."
    return dict(end=end.isoformat(), start=(end - timedelta(days=6)).isoformat(),
                headline=copy.get('headline') or headline, intro=copy.get('intro') or [intro],
                rows=top, others=ranked[10:], awards=awards, states=len(ranked), cards=sum(len(r['cards']) for r in ranked),
                total=sum(r['total'] for r in ranked), finishes=sum(r['finishes'] for r in ranked))


def standings(issues):
    """Award 10–1 points by place, once per published week, within the Sunday calendar year."""
    points = defaultdict(int)
    for issue in issues:
        for row in issue['rows']:
            points[row['code']] += 11 - row['rank']
    return sorted(((STATES[k], n) for k, n in points.items()), key=lambda row: (-row[1], row[0]))

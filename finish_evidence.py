"""Add information observed before the fight without consulting current fighter profiles."""
from collections import Counter
from datetime import date, datetime, timezone
import json
import re
from urllib.parse import urlsplit

from amateur_coverage import COVERAGE
from amateur_events import PACIFIC
from finish_results import OTHER_SPORT, PROFILE_PATHS, source_identity
from mma_discovery import comparable
from nationwide_store import verified_lineup
from regional_event_aliases import REGIONAL_EVENT_ALIASES


RECORD = re.compile(r'[0-9]{1,3}-[0-9]{1,3}-[0-9]{1,3}')
DIVISION = re.compile(r'\b(?:(?:super|junior|light)[ -])?(?:atom|straw|fly|bantam|feather|light|'
                      r'welter|middle|cruiser|heavy|catch)weight\b', re.I)
WEIGHT = re.compile(r'\b\d{2,3}(?:\.\d+)? lbs?\b', re.I)


def _name(name):
    return ' '.join(name.casefold().split())


def _pair(a, b):
    return tuple(sorted((_name(a), _name(b))))


def camo_snapshot(card, rows, schedule, metadata):
    """Retain only verified amateur bouts and public sporting facts from an upcoming CAMO page."""
    identity = source_identity(card['url'])
    if (not identity or identity[0] != 'CAMO' or source_identity(metadata.get('canonical')) != identity
            or card.get('state') != 'ca' or card.get('category') != 'mma'
            or not schedule or schedule[0] != card['date'] or metadata.get('badges') != {'amateur'}
            or metadata.get('has_results') is not False
            or comparable(metadata['title']).removeprefix('fxc ') != comparable(card['name']).removeprefix('fxc ')):
        return {}
    bouts = []
    seen = set()
    for row in rows:
        details = row.get('details', '')
        if OTHER_SPORT.search(details) or re.search(r'\b(?:boxing|pro|professional|cancelled|canceled)\b', details, re.I):
            continue
        bout = {}
        for side in ('red', 'blue'):
            fighter = row.get(side + '_fighter', {})
            url = urlsplit(fighter.get('url', ''))
            profile = PROFILE_PATHS['camo'].fullmatch(url.path)
            if (not profile or url.scheme != 'https' or url.netloc not in ('camomma.org', 'www.camomma.org')
                    or url.query or url.fragment):
                break
            key = 'camo:' + profile[1].lower()
            name = row[side]
            if key in seen or _name(name) in seen:
                return {}
            seen.update((key, _name(name)))
            bout[side] = name
            bout[side + '_id'] = key
            record = fighter.get('record', '').replace('–', '-')
            # Reject the tail of a longer tally (e.g. a fourth no-contest column).
            if RECORD.fullmatch(record) and not re.search(r'\d[–-]$', fighter.get('hometown', '')):
                bout[side + '_record'] = record
        else:
            if weight := WEIGHT.match(details):
                bout['weight_class'] = weight[0]
            bouts.append(bout)
    # A withdrawn lineup replaces older evidence. A failed request never calls this function.
    return dict(url=card['url'], date=card['date'], bouts=bouts)


def _camo_facts(snapshot, sheet, bout):
    if (sheet['state'] != 'ca' or bout.get('sport', sheet.get('sport', 'mma')) != 'mma'
            or snapshot.get('date') != sheet['date']
            or bout.get('level', sheet.get('level', 'amateur')) != 'amateur'):
        return {}
    source = source_identity(snapshot.get('url'))
    if not source or source[0] != 'CAMO' or source_identity(sheet.get('url')) != source:
        return {}
    pair = _pair(bout['winner'], bout['loser'])
    matches = [b for b in snapshot['bouts'] if _pair(b['red'], b['blue']) == pair]
    if len(matches) != 1 or pair[0] == pair[1]:
        return {}
    row = matches[0]
    facts = {'level': 'amateur'}
    if WEIGHT.fullmatch(row.get('weight_class', '')):
        facts['weight_class'] = row['weight_class']
    for result in ('winner', 'loser'):
        side = 'red' if _name(bout[result]) == _name(row['red']) else 'blue'
        profile = row[side + '_id']
        if (not profile.startswith('camo:') or not PROFILE_PATHS['camo'].fullmatch('/fighters/' + profile[5:])
                or bout.get(result + '_id', profile) != profile or row['red_id'] == row['blue_id']):
            return {}
        facts[result + '_id'] = profile
        record = row.get(side + '_record', '')
        if RECORD.fullmatch(record) and not bout.get(result + '_record'):
            facts[result + '_record'] = record
            facts[result + '_record_url'] = snapshot['url']
    return facts


def _fields(details, label, sport):
    """Do not infer a named division from pounds or a pro/am classification from the round count."""
    if OTHER_SPORT.search(details) or re.search(r'\b(?:reported|possible|pending|tbd|tba)\b', details, re.I):
        return {}
    sports = set(re.findall(r'\b(?:mma|boxing)\b', details.lower()))
    if len(sports) > 1 or (sports and sport not in sports and not re.search(r'\bmma\b.*\bboxing\b', label, re.I)):
        return {}
    if not sports and (OTHER_SPORT.search(label) or len(re.findall(r'\b(?:mma|boxing)\b', label, re.I)) > 1):
        return {}
    facts = {}
    divisions = DIVISION.findall(details) or WEIGHT.findall(details)
    if len(divisions) == 1:
        facts['weight_class'] = divisions[0]
    if not re.search(r'\b(?:pro|professional|amateur)\b', details, re.I):
        details = label if re.fullmatch(r'(?:pro|professional|amateur) (?:boxing|mma)', label, re.I) else ''
    if not re.search(r'\bpro[- /]am\b', details, re.I):
        levels = re.findall(r'\b(pro|professional|amateur)\b', details, re.I)
        if len(levels) == 1:
            facts['level'] = 'amateur' if levels[0].lower() == 'amateur' else 'pro'
    return dict(facts, sport=next(iter(sports), sport)) if facts else {}


def _curated(slug, sheet):
    """The dated editorial cards distinguish disciplines for each matchup on mixed shows."""
    card = COVERAGE.get(slug)
    if (not card or card.get('state', 'ca') != sheet['state'] or card['date'] != sheet['date']
            or not card.get('official_url', '').startswith('https://') or not card.get('source_checked_on')
            or card['source_checked_on'] >= sheet['date']):
        return {}
    holds = {_pair(*pair) for pair in card.get('research_holds', ())}
    entries = dict(card.get('bout_disciplines', {}))
    for row in card.get('promoter_bouts', ()):
        if row.get('research'):
            entries.setdefault((row['red'], row['blue']), row.get('details', ''))
    return {_pair(*pair): _fields(details, card['sport'], card['category'])
            for pair, details in entries.items() if _pair(*pair) not in holds}


def _before(stamp, day, zone):
    return type(stamp) is int and stamp > 0 and datetime.fromtimestamp(stamp, zone).date() < date.fromisoformat(day)


def _stored(db, days):
    """Read only current, dated lineup revisions and our separate CAMO snapshots."""
    rows = db("""SELECT c.slug,c.day,c.state,c.sport,c.fingerprint,c.payload,l.first_seen,l.lineup,r.checked,r.payload
                 FROM nationwide_cards c
                 LEFT JOIN nationwide_lineups l ON l.slug=c.slug AND l.fingerprint=c.fingerprint
                 LEFT JOIN nationwide_research r ON r.job='finish-pre:' || c.slug
                 WHERE c.day BETWEEN ? AND ? AND c.status!='cancelled'
                   AND (l.slug IS NOT NULL OR r.job IS NOT NULL)""", (min(days), max(days)))
    for slug, day, state, sport, fingerprint, payload, seen, raw, checked, cached in rows:
        try:
            card = json.loads(payload)
            if (not card.get('calendar_visible', True) or card.get('duplicate_of')
                    or (card['state'], card['date'], card['category']) != (state, day, sport)):
                continue
            snapshot, details = {}, {}
            if cached and _before(checked, day, PACIFIC):
                saved = json.loads(cached)
                if saved['fingerprint'] == fingerprint and saved['url'] == card['url']:
                    snapshot = saved
            # UTC midnight is before local midnight in all US states. Reject fight-day edits.
            if raw and source_identity(card['url']) and _before(seen, day, PACIFIC if state == 'ca' else timezone.utc):
                bouts = verified_lineup(raw, state, sport)
                pairs = Counter(_pair(b['red'], b['blue']) for b in bouts)
                for row in bouts:
                    pair = _pair(row['red'], row['blue'])
                    if pairs[pair] == 1:
                        details[pair] = _fields(row.get('details', ''), card.get('sport_label', ''), sport)
            yield (slug, state, day), (details, snapshot, source_identity(card['url']))
        except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError):
            continue


def enrich_sheets(db, sheets):
    """Join exact event and opponent identities. Never change an official result or the source sheet."""
    sheets = list(sheets)
    if not sheets:
        return []
    stored = dict(_stored(db, {s['date'] for s in sheets}))
    enriched = []
    for sheet in sheets:
        slug = sheet.get('slug', '')
        details, snapshot, source = stored.get((slug, sheet['state'], sheet['date']), ({}, {}, None))
        if source and source != source_identity(sheet.get('url')):
            details = {}
        curated = _curated(REGIONAL_EVENT_ALIASES.get(slug, slug), sheet)
        bouts = []
        for bout in sheet['bouts']:
            pair = _pair(bout['winner'], bout['loser'])
            facts = {}
            for evidence in (curated.get(pair), details.get(pair)):
                if evidence and evidence['sport'] == bout.get('sport', sheet.get('sport', evidence['sport'])):
                    facts.update({k: v for k, v in evidence.items() if k != 'sport'})
            if snapshot:
                try:
                    facts.update(_camo_facts(snapshot, sheet, bout))
                except (ValueError, TypeError, KeyError, AttributeError):
                    pass
            bouts.append({**facts, **bout})
        enriched.append(dict(sheet, bouts=bouts))
    return enriched

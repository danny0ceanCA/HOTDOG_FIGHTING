"""Bounded, public history checks outside the website and database transactions."""
import json
from urllib.parse import urlsplit

from finish_profiles import lookup_classified, lookup_record, profile_url
from ufc_events import fetch_document


PREFIX = 'finish-history:'


def _request(sheet, bout, side):
    ident = bout.get(side + '_id')
    sport = bout.get('sport', sheet.get('sport', 'mma'))
    path = bout.get(side + '_path')
    url = profile_url(ident, path)
    if not url or bout.get(side + '_record'):
        return None
    level = bout.get('level') or sheet.get('level')
    if level not in ('pro', 'amateur'):
        if not ident.startswith('registry:'):
            return None
        level = 'unknown'
    day = sheet['date']
    job = f'{PREFIX}{day}:{ident}:{sport}:{level}'
    return job, dict(fighter_id=ident, name=bout[side], path=path, sport=sport, level=level, before=day)


def _cached(db, sheets):
    days = [s['date'] for s in sheets]
    if not days:
        return {}
    return {job: (stamp, json.loads(raw)) for job, stamp, raw in db(
        'SELECT job,checked,payload FROM nationwide_research WHERE job>=? AND job<?',
        (PREFIX + min(days), PREFIX + max(days) + ';'))}


def apply_records(db, sheets):
    """Only apply a profile to its own dated ID. Never change a winner or method."""
    cached = _cached(db, sheets)
    for sheet in sheets:
        for bout in sheet['bouts']:
            found = {}
            for side in ('winner', 'loser'):
                task = _request(sheet, bout, side)
                if task and task[0] in cached:
                    info = cached[task[0]][1]
                    if info.get('level') in ('pro', 'amateur') and info['name'] == bout[side]:
                        found[side] = info
            if (bout.get('level') or sheet.get('level')) not in ('pro', 'amateur'):
                levels = {info['level'] for info in found.values()}
                if len(found) != 2 or len(levels) != 1:
                    continue
                bout['level'] = levels.pop()
            for side, info in found.items():
                if info.get('record') and info['level'] == (bout.get('level') or sheet.get('level')):
                    bout[side + '_record'] = info['record']
                    bout[side + '_record_url'] = info['url']
    return sheets


def _fetch(url):
    return fetch_document(url, 'text/html', allowed_hosts=(urlsplit(url).hostname,))


def research_one(store, sheets, now):
    """At most one profile per poll. Retry an unavailable history once after six hours."""
    with store.transaction() as db:
        saved = _cached(db, sheets)
    for sheet in sheets:
        for bout in sheet['bouts']:
            for side in ('winner', 'loser'):
                request = _request(sheet, bout, side)
                if not request:
                    continue
                job, args = request
                checked, info = saved.get(job, (0, {}))
                if info.get('record') or info.get('attempts', 0) >= 2 or now < checked + 6 * 3600:
                    continue
                url = profile_url(args['fighter_id'], args['path'])
                level = args.pop('level')
                if level == 'unknown':
                    result = lookup_classified(**args, get=_fetch)
                    level, record = result or (None, None)
                else:
                    record = lookup_record(**args, level=level, get=_fetch)
                store.save_research(job, now, dict(record=record, level=level, name=bout[side],
                                                  attempts=info.get('attempts', 0) + 1, url=url))
                return True
    return False

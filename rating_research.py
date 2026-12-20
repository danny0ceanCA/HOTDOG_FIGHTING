"""Bounded, public history checks outside the website and database transactions."""
import json
from urllib.parse import urlsplit

from finish_profiles import lookup_classified, lookup_history, lookup_record, profile_url
from ufc_events import fetch_document


PREFIX = 'finish-history-v2:'


def _request(sheet, bout, side):
    ident = bout.get(side + '_id')
    sport = bout.get('sport', sheet.get('sport', 'mma'))
    path = bout.get(side + '_path')
    url = profile_url(ident, path)
    if not url or bout.get(side + '_record') == '0-0-0':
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
                if info['level'] != (bout.get('level') or sheet.get('level')):
                    continue
                if info.get('bouts'):
                    bout[side + '_evidence'] = dict(url=info['url'], bouts=info['bouts'])
                if info.get('record') and not bout.get(side + '_record'):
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
                if (info.get('complete') or info.get('attempts', 0) >= 2
                        or (checked and now < checked + 6 * 3600)):
                    continue
                url = profile_url(args['fighter_id'], args['path'])
                level = args.pop('level')
                page = {}

                def read(link):
                    if link not in page:
                        page[link] = _fetch(link)
                    return page[link]

                if level == 'unknown':
                    result = lookup_classified(**args, get=read)
                    level, record = result or (None, None)
                else:
                    record = lookup_record(**args, level=level, get=read)
                bouts = lookup_history(**args, level=level, get=read) if page and level else None
                store.save_research(job, now, dict(record=record, level=level, name=bout[side], bouts=bouts,
                                                  complete=bool(record or bouts),
                                                  attempts=info.get('attempts', 0) + 1, url=url))
                return True
    return False


MONTH = 28 * 24 * 3600


def enroll_profiles(db, fighters, now):
    """Schedule linked profiles even when the person is absent on subsequent cards."""
    pending = []
    opponents = {}
    for ident, f in fighters.items():
        profile = f.get('profile')
        if not profile or f['level'] not in ('pro', 'amateur'):
            continue
        path = f.get('profile_path')
        public = profile_url(profile, path)
        tap_url = f.get('tap_url')
        if not public and not tap_url:
            continue
        job = dict(fighter_id=profile, name=f.get('profile_name', f['name']), sport=f['sport'],
                   level=f['level'], path=path, tap_url=tap_url, tap_name=f.get('tap_name', f['name']),
                   dates=sorted({b['date'] for b in f['history']}))
        # Stagger recurring checks. Give incomplete histories priority.
        ready = now if not f['history_count'] and f.get('prior') != 0 else now + MONTH
        pending.append((ident, ready, json.dumps(job)))
        # One extra layer of research, using only exact opponent links. These
        # jobs cannot enqueue their own opponents or create public entries.
        for b in f['history']:
            other = b.get('opponent_id')
            href = b.get('opponent_path')
            if not profile_url(other, href):
                continue
            ref = '/'.join((f['sport'], f['level'], other))
            if ref in fighters:
                continue
            opponents[ref] = dict(fighter_id=other, name=b['opponent'], sport=f['sport'], level=f['level'],
                                  path=href, dates=[], tap_url=None, tap_name=None, opponent=True)
    for start in range(0, len(pending), 100):
        batch = pending[start:start+100]
        placeholders = ','.join(['(?,?,?)'] * len(batch))
        db('INSERT INTO nationwide_rating_profiles(ident,next_check,request) VALUES ' + placeholders +
           ' ON CONFLICT(ident) DO UPDATE SET request=excluded.request',
           tuple(value for row in batch for value in row))
    entries = [(k, now + 3600, json.dumps(job)) for k, job in opponents.items()]
    for start in range(0, len(entries), 100):
        batch = entries[start:start+100]
        placeholders = ','.join(['(?,?,?)'] * len(batch))
        db('INSERT INTO nationwide_rating_profiles(ident,next_check,request) VALUES ' + placeholders +
           ' ON CONFLICT(ident) DO NOTHING', tuple(value for row in batch for value in row))


def refresh_one(store, now, before):
    """Refresh at most one profile during an idle poll. Never fetch inside a transaction."""
    with store.transaction(write=True) as db:
        row = db('''SELECT ident,request FROM nationwide_rating_profiles WHERE next_check<=?
                    ORDER BY next_check,ident LIMIT 1''', (now,)).fetchone()
        if not row:
            return False
        ident, raw = row
        lease = now + 6 * 3600
        if not db('''UPDATE nationwide_rating_profiles SET next_check=?
                     WHERE ident=? AND next_check<=?''', (lease, ident, now)).rowcount:
            return False
    args = json.loads(raw)
    opponent = args.pop('opponent', False)
    seen = set(args.pop('dates'))
    tap_url, tap_name = args.pop('tap_url'), args.pop('tap_name')
    url = profile_url(args['fighter_id'], args['path'])
    if url:
        bouts = lookup_history(**args, before=before, get=_fetch)
    else:
        from finish_tapology import lookup_tapology
        url = tap_url
        bouts = lookup_tapology(url, tap_name, args['sport'], args['level'], before, _fetch)
    if bouts is None:
        return True
    added = [b for b in bouts if b['date'] not in seen and b['date'] < before]
    payload = json.dumps(dict(url=url, bouts=added, opponent=opponent)) if added else ''
    with store.transaction(write=True) as db:
        db('''UPDATE nationwide_rating_profiles SET next_check=?,additions=?
              WHERE ident=? AND next_check=? AND request=?''', (now + MONTH, payload, ident, lease, raw))
    return True


def profile_updates(db, week):
    """Do not admit a future result to an earlier Sunday, even during a retry."""
    updates = {}
    for ident, raw in db("SELECT ident,additions FROM nationwide_rating_profiles WHERE additions<>''"):
        evidence = json.loads(raw)
        bouts = [b for b in evidence['bouts'] if b['date'] <= week]
        if bouts:
            updates[ident] = dict(evidence, bouts=bouts)
    return updates

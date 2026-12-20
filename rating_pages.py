"""Browse the weekly public fighter and promoter ratings without recalculating ranks."""
from datetime import date, timedelta
import os
from sqlite3 import Error as SQLiteError
from unicodedata import normalize

from flask import abort, redirect, render_template, request, url_for
from psycopg import Error as PostgresError

from mma_discovery import candidate_url
from nationwide_store import STATES
from opposition import qualified
from rating_store import public_snapshot
from regional_comparison import comparisons


PAGE_SIZE = 25
RANKINGS_PATH = '/regional/rankings'
SPORTS = {'mma': 'MMA', 'boxing': 'Boxing'}
LEVELS = {'pro': 'Pro', 'amateur': 'Amateur', 'unknown': 'Level unknown'}
STATUSES = {'ranked': 'Ranked', 'provisional': 'Provisional', 'new': 'New this week'}
CONFIDENCE = {name.lower(): name for name in ('High', 'Medium', 'Low')}


def rankings_public():
    return os.getenv('REGIONAL_RANKINGS_PUBLIC') == '1'


def _key(text):
    return ''.join(ch for ch in normalize('NFKD', text.casefold()) if ch.isalnum())


def _filters(fighters):
    args = request.args
    opts = {'q': args.get('q', '').strip()[:100]}
    if not fighters:
        opts['view'] = 'promoters'
    choices = {'status': STATUSES, 'confidence': CONFIDENCE}
    if fighters:
        opts['division'] = args.get('division', '').strip()[:80]
        choices.update(sport=SPORTS, level=LEVELS, state=STATES)
    for key, values in choices.items():
        value = args.get(key, '').lower()
        if value in values:
            opts[key] = value
    return {k: v for k, v in opts.items() if v}


def _matches(rows, fighters, end, filters):
    start = (date.fromisoformat(end) - timedelta(days=6)).isoformat()
    query = _key(filters.get('q', ''))
    status = filters.get('status')
    for row in rows:
        if any(key in filters and row[key] != filters[key] for key in ('sport', 'level')):
            continue
        if query and query not in _key(row['name']):
            continue
        confidence = (row.get('confidence') or '').lower()
        if 'confidence' in filters and confidence != filters['confidence']:
            continue
        division = (row.get('division') or '').strip()
        if 'division' in filters and (division or 'unknown').casefold() != filters['division'].casefold():
            continue
        if 'state' in filters and filters['state'] != row.get('last_state'):
            continue
        new = start <= row['first_seen'] <= end
        can_rank = qualified(row) if fighters else row['cards'] >= 3
        rank = row['rank'] if can_rank and not row['provisional'] else None
        if ((status == 'new' and not new) or (status == 'ranked' and not rank)
                or (status == 'provisional' and rank)):
            continue
        yield dict(row, rank=rank, new=new, division=division, confidence=CONFIDENCE.get(confidence),
                   value=row['rating' if fighters else 'score'])


def _fight_details(row, end):
    # An opponent's network can span states where this fighter has never competed.
    row['linked_states'] = sorted(set(row.get('linked_states') or ()).intersection(STATES))
    row['history_url'] = candidate_url(row.get('history_url') or '')[0]
    row['history'] = sorted(
        (dict(b, url=candidate_url(b.get('url') or '')[0]) for b in row.get('history', ())
         if b['date'] <= end and b['result'] in ('W', 'L', 'D')),
        key=lambda b: b['date'], reverse=True)


def register_rating_pages(app):
    @app.before_request
    def hide_private_rankings():
        # Also cover automatic OPTIONS responses and the week-picker redirect.
        if request.path == RANKINGS_PATH or request.path.startswith(RANKINGS_PATH + '/'):
            if not rankings_public():
                abort(404)

    @app.get(RANKINGS_PATH)
    @app.get(RANKINGS_PATH + '/<week>')
    def regional_rankings(week=None):
        store = app.extensions.get('nationwide')
        if store is None:
            abort(404)
        fighters = request.args.get('view') != 'promoters'
        filters = _filters(fighters)
        selected = week or request.args.get('week')
        if selected:
            try:
                sunday = date.fromisoformat(selected)
            except ValueError:
                abort(404)
            if sunday.weekday() != 6 or sunday.isoformat() != selected:
                abort(404)
            if not week:
                return redirect(url_for('regional_rankings', week=selected, **filters))
        try:
            snapshot, weeks = public_snapshot(store, week)
        except (SQLiteError, PostgresError) as exc:
            app.logger.warning('Regional ratings unavailable (%s)', type(exc).__name__)
            abort(503)
        if not snapshot or (week and snapshot['end'] != week):
            abort(404)
        end = snapshot['end']
        group = 'fighters' if fighters else 'promoters'
        divisions = {}
        pool = snapshot[group]
        compare = None
        if fighters:
            available = sorted({r['division'] for r in pool if r.get('division')})
            divisions = {label: label for label in available}
            divisions['unknown'] = 'Class unknown'
            # Keep a selected class visible when going back to an earlier week.
            if 'division' in filters:
                label = filters['division']
                filters['division'] = next((d for d in divisions if d.casefold() == label.casefold()), label)
                divisions.setdefault(filters['division'], label)
            if (filters.get('sport') and filters.get('level') in ('pro', 'amateur')
                    and filters.get('division') in available):
                # A search or page change must not alter the comparison group.
                pool = [row for row in pool if all(row.get(k) == filters[k]
                        for k in ('sport', 'level', 'division'))]
                if pool:
                    compare = comparisons(pool)
        rows = sorted(_matches(pool, fighters, end, filters),
                      key=lambda r: (not r['rank'], r['rank'] or 0, -r['value'], r['name'].casefold()))
        count = len(rows)
        pages = max(1, (count + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(pages, max(1, request.args.get('page', 1, type=int)))
        offset = (page - 1) * PAGE_SIZE
        visible = rows[offset:offset + PAGE_SIZE]
        for row in visible:
            row['source_url'] = candidate_url(row.get('source_url') or '')[0]
            if fighters:
                _fight_details(row, end)
        return render_template(
            'regional_rankings.html', end=end, weeks=weeks, fighters=fighters, group=group,
            has_issue=snapshot.get('has_issue', True), rows=visible, page=page, pages=pages,
            count=count, offset=offset, filters=filters, sports=SPORTS, levels=LEVELS, statuses=STATUSES,
            divisions=divisions, confidence=CONFIDENCE, states=STATES, compare=compare,
            counts={key: len(snapshot[key]) for key in ('fighters', 'promoters')},
            clear_url=url_for('regional_rankings', week=end, view=None if fighters else 'promoters'))

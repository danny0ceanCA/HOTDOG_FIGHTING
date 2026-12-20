"""Browse the weekly public fighter and promoter ratings without recalculating ranks."""
from datetime import date, timedelta
from sqlite3 import Error as SQLiteError
from unicodedata import normalize

from flask import abort, redirect, render_template, request, url_for
from psycopg import Error as PostgresError

from mma_discovery import candidate_url
from rating_store import public_snapshot


PAGE_SIZE = 25
SPORTS = {'mma': 'MMA', 'boxing': 'Boxing'}
LEVELS = {'pro': 'Pro', 'amateur': 'Amateur', 'unknown': 'Level unknown'}
STATUSES = {'ranked': 'Ranked', 'provisional': 'Provisional', 'new': 'New this week'}


def _key(text):
    return ''.join(ch for ch in normalize('NFKD', text.casefold()) if ch.isalnum())


def _filters(fighters):
    args = request.args
    opts = {'q': args.get('q', '').strip()[:100]}
    if not fighters:
        opts['view'] = 'promoters'
    choices = {'status': STATUSES}
    if fighters:
        choices.update(sport=SPORTS, level=LEVELS)
    for key, values in choices.items():
        if args.get(key) in values:
            opts[key] = args[key]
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
        new = start <= row['first_seen'] <= end
        qualified = (row['total'] >= 3 and row['level'] in ('pro', 'amateur')) if fighters else row['cards'] >= 3
        rank = row['rank'] if qualified and not row['provisional'] else None
        if ((status == 'new' and not new) or (status == 'ranked' and not rank)
                or (status == 'provisional' and rank)):
            continue
        yield dict(row, rank=rank, new=new, value=row['rating' if fighters else 'score'])


def register_rating_pages(app):
    @app.get('/regional/rankings')
    @app.get('/regional/rankings/<week>')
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
        rows = sorted(_matches(snapshot[group], fighters, end, filters),
                      key=lambda r: (not r['rank'], r['rank'] or 0, -r['value'], r['name'].casefold()))
        count = len(rows)
        pages = max(1, (count + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(pages, max(1, request.args.get('page', 1, type=int)))
        offset = (page - 1) * PAGE_SIZE
        visible = rows[offset:offset + PAGE_SIZE]
        for row in visible:
            row['source_url'] = candidate_url(row.get('source_url') or '')[0]
        return render_template(
            'regional_rankings.html', end=end, weeks=weeks, fighters=fighters, group=group,
            has_issue=snapshot.get('has_issue', True), rows=visible, page=page, pages=pages,
            count=count, offset=offset, filters=filters, sports=SPORTS, levels=LEVELS, statuses=STATUSES,
            counts={key: len(snapshot[key]) for key in ('fighters', 'promoters')},
            clear_url=url_for('regional_rankings', week=end, view=None if fighters else 'promoters'))

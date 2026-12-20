"""Readers can follow the current national feature or bookmark a dated edition."""
from datetime import date, datetime, timedelta
from sqlite3 import Error as SQLiteError

from flask import abort, redirect, render_template, url_for
from psycopg import Error as PostgresError

from amateur_events import PACIFIC
from monday_finish import standings
from rating_pages import rankings_public, register_rating_pages
from regional_map import STATE_SHAPES
from weekly_publication import latest_week, week_and_archive


def date_range(end):
    last = date.fromisoformat(end)
    first = last - timedelta(days=6)
    left = first.strftime('%b %-d' if first.year == last.year else '%b %-d, %Y')
    right = last.strftime('%-d, %Y' if first.month == last.month else '%b %-d, %Y')
    return f'{left}–{right}'


def weekly_spotlight(app):
    if not (store := app.extensions.get('nationwide')):
        return None
    try:
        latest = latest_week(store)
    except (SQLiteError, PostgresError) as error:
        app.logger.warning('Weekly coverage unavailable (%s)', type(error).__name__)
        return None
    if latest:
        latest['dates'] = date_range(latest['end'])
        latest['ranks'] = {r['code']: r['rank'] for r in latest['rows']}
    return latest


def register_weekly_pages(app):
    register_rating_pages(app)

    @app.get('/regional/monday-finish')
    def current_finish():
        latest = weekly_spotlight(app)
        if not latest:
            abort(404)
        return redirect(url_for('monday_finish', week=latest['end']))

    @app.get('/regional/monday-finish/<week>')
    def monday_finish(week):
        store = app.extensions.get('nationwide')
        if not store:
            abort(404)
        issue, archive = week_and_archive(store, week)
        if not issue:
            abort(404)
        end = date.fromisoformat(week)
        previous = (end - timedelta(days=7)).isoformat()
        prior = next((item for item in archive if item['end'] == previous), None)
        positions = {r['code']: r['rank'] for r in prior['rows']} if prior else {}
        season = [item for item in archive if week[:4] <= item['end'] <= week]
        return render_template('monday_finish.html', issue=issue, shapes=STATE_SHAPES,
                               show_ratings=rankings_public() and issue['has_ratings'],
                               ranked={row['code']: row for row in issue['rows']}, prior=positions,
                               standings=standings(season), archive=archive, date_range=date_range,
                               published=datetime.fromisoformat(issue['published_at']).astimezone(PACIFIC),
                               updated=datetime.fromisoformat(issue['updated_at']).astimezone(PACIFIC),
                               share_path=url_for('monday_finish', week=week))

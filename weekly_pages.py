"""Readers can follow the current national feature or bookmark a dated edition."""
from datetime import date, datetime, timedelta
from sqlite3 import Error as SQLiteError

from flask import abort, redirect, render_template, url_for
from psycopg import Error as PostgresError

from amateur_events import PACIFIC
from monday_finish import standings, weekly_points
from nationwide_store import STATES
from rating_pages import rankings_public, register_rating_pages
from regional_map import STATE_SHAPES
from weekly_publication import completed_week, latest_week, publication_time, published_weeks, week_and_archive


def date_range(end):
    last = date.fromisoformat(end)
    first = last - timedelta(days=6)
    left = f'{first:%b} {first.day}'
    if first.year != last.year:
        left += f', {first.year}'
    right = f'{last.day}, {last.year}'
    if first.month != last.month:
        right = f'{last:%b} {right}'
    return f'{left}–{right}'


def _season_rows(season):
    state_codes = {name: code for code, name in STATES.items()}
    places = {}
    rows = {}
    for position, (name, points) in enumerate(standings(season), 1):
        rank = places.setdefault(points, position)
        rows[state_codes[name]] = dict(name=name, points=points, rank=rank)
    return rows


def _point_columns(editions):
    return [dict(end=date.fromisoformat(item['end']), points=weekly_points(item))
            for item in reversed(editions)]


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

    @app.get('/regional/monday-finish/archive')
    @app.get('/regional/monday-finish/archive/<year>')
    def monday_archive(year=None):
        store = app.extensions.get('nationwide')
        if not store or not (archive := published_weeks(store)):
            abort(404)
        years = list(dict.fromkeys(item['end'][:4] for item in archive))
        year = year or years[0]
        if year not in years:
            abort(404)
        season = [item for item in archive if item['end'][:4] == year]
        return render_template('monday_archive.html', year=year, years=years, editions=season,
                               latest=archive[0]['end'], date_range=date_range,
                               weeks=_point_columns(season), season_rows=_season_rows(season))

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
        season = [issue] + [item for item in archive if week[:4] <= item['end'] < week]
        # Keep the last two published weeks visible even as the season grows.
        recent_weeks = _point_columns(season[:2])
        updates_until = (publication_time(end + timedelta(days=7))
                         if completed_week(datetime.now(PACIFIC)) == end else None)
        weekly_rows = {row['code']: row for row in issue['rows'] + issue['others']}
        return render_template('monday_finish.html', issue=issue, shapes=STATE_SHAPES,
                               show_ratings=rankings_public() and issue['has_ratings'],
                               weekly_rows=weekly_rows, prior=positions, season_rows=_season_rows(season),
                               recent_weeks=recent_weeks, updates_until=updates_until,
                               archive=archive, date_range=date_range,
                               published=datetime.fromisoformat(issue['published_at']).astimezone(PACIFIC),
                               updated=datetime.fromisoformat(issue['updated_at']).astimezone(PACIFIC),
                               share_path=url_for('monday_finish', week=week))

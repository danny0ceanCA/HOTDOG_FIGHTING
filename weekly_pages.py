"""Readers can follow the current national feature or bookmark a dated edition."""
from datetime import date, datetime, timedelta
from sqlite3 import Error as SQLiteError

from flask import abort, redirect, render_template, url_for
from psycopg import Error as PostgresError

from amateur_events import PACIFIC
from monday_finish import standings, weekly_points
from nationwide_store import STATES
from rating_pages import rankings_public, register_rating_pages
from regional_discussion import MONDAY_FINISH_SLUG, discussion_response
from regional_map import STATE_SHAPES
from weekly_publication import completed_week, publication_time, published_weeks, week_and_archive


YEAR_END = dict(
    slug='2026-year-end', end='2026-12-27', special='2026 Year-End Special',
    headline='California Took First Without Winning a Week', staff_pen_name='Mike Thompson',
    published_at='2026-12-29T19:25:15+00:00',
    deck='Oregon had the best night. Idaho came within a fraction of a point of spoiling California’s '
         'December. And somewhere in Minnesota, there’s a middleweight we’d love to introduce to Nurlan Kismetollayev.',
)


def _year_end(archive):
    """The column reviews two scored editions. It never enters the worker's points or ratings."""
    weeks = [item for item in archive if item['end'] in ('2026-12-13', '2026-12-20')]
    if len(weeks) != 2:
        return None
    rows = _season_rows(weeks)
    # Only attach the column to the standings it describes.
    if [(code, row['points']) for code, row in list(rows.items())[:4]] != [
            ('ca', 16), ('nj', 12), ('id', 10), ('or', 10)]:
        return None
    return dict(YEAR_END, season_rows=rows, ranks={code: row['rank'] for code, row in rows.items()},
                states=len(rows), total=sum(w['total'] for w in weeks), finishes=sum(w['finishes'] for w in weeks))


def _editions(archive):
    special = _year_end(archive)
    if not special:
        return archive
    return sorted([*archive, special], key=lambda item: item['end'], reverse=True)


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
        editions = _editions(published_weeks(store))
    except (SQLiteError, PostgresError) as error:
        app.logger.warning('Weekly coverage unavailable (%s)', type(error).__name__)
        return None
    if not editions:
        return None
    latest = editions[0]
    if not latest.get('special'):
        latest['dates'] = date_range(latest['end'])
        latest['ranks'] = {r['code']: r['rank'] for r in latest['rows']}
    return latest


def _edition_page(issue, **context):
    # Keep discussions attached to the edition when a result changes its headline.
    key = issue.get('slug', issue['end'])

    def render(**discussion):
        return render_template('monday_finish.html', issue=issue, date_range=date_range,
                               published=datetime.fromisoformat(issue['published_at']).astimezone(PACIFIC),
                               **context, **discussion)

    return discussion_response('monday_finish', 'submit_monday_comment', slug=MONDAY_FINISH_SLUG,
                               thread_key=f'story:{key}', thread_title=issue['headline'], render=render)


def register_weekly_pages(app):
    register_rating_pages(app)

    @app.get('/regional/monday-finish')
    def current_finish():
        latest = weekly_spotlight(app)
        if not latest:
            abort(404)
        return redirect(url_for('monday_finish', week=latest.get('slug', latest['end'])))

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
        editions = _editions(archive)
        return render_template('monday_archive.html', year=year, years=years,
                               editions=[item for item in editions if item['end'][:4] == year],
                               latest=editions[0].get('slug', editions[0]['end']), date_range=date_range,
                               weeks=_point_columns(season), season_rows=_season_rows(season))

    @app.get('/regional/monday-finish/<week>')
    @app.post('/regional/monday-finish/<week>/comments', endpoint='submit_monday_comment')
    def monday_finish(week):
        store = app.extensions.get('nationwide')
        if not store:
            abort(404)
        if week in (YEAR_END['slug'], YEAR_END['end']):
            archive = published_weeks(store)
            special = _year_end(archive)
            if week == YEAR_END['slug']:
                if not special:
                    abort(404)
                return _edition_page(special, archive=archive, season_rows=special['season_rows'])
            if special and not any(item['end'] == week for item in archive):
                return redirect(url_for('monday_finish', week=special['slug']))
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
        return _edition_page(issue, shapes=STATE_SHAPES, show_ratings=rankings_public() and issue['has_ratings'],
                             weekly_rows=weekly_rows, prior=positions, season_rows=_season_rows(season),
                             recent_weeks=recent_weeks, updates_until=updates_until, archive=_editions(archive),
                             updated=datetime.fromisoformat(issue['updated_at']).astimezone(PACIFIC))

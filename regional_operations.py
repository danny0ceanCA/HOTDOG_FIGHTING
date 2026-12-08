"""Owner controls for Regional calendar imports and per-card interview limits in the local desk."""
from contextlib import closing
from datetime import datetime
import sqlite3
from threading import Lock, Thread

from flask import abort, flash, redirect, render_template, request, url_for

from amateur_events import (
    PACIFIC, REGIONAL_STATES, cached_amateur_events, refresh_amateur_events, refresh_amateur_lineups,
    refresh_nevada_events, refresh_regional_boxing,
)
from interview_storage import reserved_fighter_spots


def register_operations(app, require_owner, desk_event, get_store, max_slots, max_minutes):
    db_file = app.config['DB_FILE']
    with closing(sqlite3.connect(db_file)) as conn, conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS local_desk_limits (
            event_slug TEXT PRIMARY KEY, slots INTEGER NOT NULL,
            minutes INTEGER NOT NULL, voice_paused INTEGER NOT NULL)''')

    def limits(slug):
        with closing(sqlite3.connect(db_file)) as conn:
            row = conn.execute('SELECT slots, minutes, voice_paused FROM local_desk_limits WHERE event_slug=?',
                               (slug,)).fetchone()
        slots, minutes, paused = row or (max_slots, max_minutes, 0)
        return dict(slots=slots, minutes=minutes, paused=bool(paused))

    app.extensions['desk_limits'] = limits
    guard = Lock()
    refresh = dict(running=False, started='', finished='', counts={}, error='')
    source_labels = {'mma': 'CAMO', 'boxing': 'California USA Boxing',
                     'nv-nsac-professional': 'Nevada commission professional',
                     'nv-nsac-amateur': 'Nevada commission amateur'}
    source_labels.update((code + '-usab', name + ' USA Boxing') for code, name in REGIONAL_STATES.items()
                         if code != 'ca')

    def now():
        return datetime.now(PACIFIC).strftime('%b %d, %Y · %I:%M %p %Z')

    def import_calendars():
        counts = {}
        error = ''
        try:
            counts = refresh_amateur_events(db_file)
            refresh_amateur_lineups(db_file)
            counts.update(refresh_nevada_events(db_file))
            counts.update(refresh_regional_boxing(db_file))
        except Exception:
            app.logger.exception('Local Regional calendar refresh interrupted')
            error = 'Refresh interrupted. Check the source results below and retry.'
        finally:
            with guard:
                refresh.update(running=False, finished=now(), counts=counts, error=error)

    @app.route('/interview-desk/<slug>/operations', methods=['GET', 'POST'])
    def desk_operations(slug):
        require_owner()
        event = desk_event(slug)
        status = 200
        error = ''
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'refresh':
                with guard:
                    if not refresh['running']:
                        refresh.update(running=True, started=now(), finished='', counts={}, error='')
                        Thread(target=import_calendars, daemon=True, name='regional-desk-refresh').start()
                return redirect(url_for('desk_operations', slug=slug, _anchor='source-calendars'), code=303)
            if action != 'limits':
                abort(400)
            slots = request.form.get('slots', type=int)
            minutes = request.form.get('minutes', type=int)
            if slots is None or minutes is None or not 1 <= slots <= max_slots or not 1 <= minutes <= max_minutes:
                error, status = 'Choose limits within the displayed ranges.', 422
            else:
                # Serialize the settings change with reservations and voice starts for this card.
                with get_store().card(slug, write=True) as entries:
                    reserved = reserved_fighter_spots(entries)
                    if slots < reserved:
                        error, status = f'{reserved} spots are already reserved. Release unused invites first.', 409
                    else:
                        with closing(sqlite3.connect(db_file)) as conn, conn:
                            conn.execute('''INSERT INTO local_desk_limits VALUES (?, ?, ?, ?)
                                ON CONFLICT(event_slug) DO UPDATE SET slots=excluded.slots,
                                minutes=excluded.minutes, voice_paused=excluded.voice_paused''',
                                         (slug, slots, minutes, request.form.get('paused') == 'yes'))
                if not error:
                    flash('Interview settings saved for this card.')
                    return redirect(url_for('desk_operations', slug=slug), code=303)
        with guard:
            snapshot = refresh.copy()
        cached = {sport: len(cards) for sport, cards in cached_amateur_events(db_file).items()}
        return render_template('local_desk.html', view='operations', slug=slug, event=event,
                               limits=limits(slug), max_slots=max_slots, max_minutes=max_minutes,
                               refresh=snapshot, cached=cached, source_labels=source_labels, error=error), status

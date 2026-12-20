"""Calendar and lineup overrides for the local Regional desk."""

from contextlib import closing
from datetime import date, datetime
import json
import re
import sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

from flask import abort, flash, redirect, render_template, request, url_for

from amateur_coverage import COVERAGE, event_bout_lineup, has_final_lineup, research_promoter_bouts
from amateur_events import AMATEUR_SPORTS, PACIFIC, STARTER_CARDS, cached_amateur_lineup, regional_event


class LocalCards:
    def __init__(self, db_file):
        self.db_file = db_file
        with closing(self.connect()) as conn, conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS desk_event_details (
                slug TEXT PRIMARY KEY, sport TEXT NOT NULL, details TEXT NOT NULL, revision INTEGER NOT NULL)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS desk_event_lineups (
                slug TEXT PRIMARY KEY, lineup TEXT, revision INTEGER NOT NULL)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS desk_fighter_slots (
                slug TEXT NOT NULL, slot INTEGER NOT NULL, fighter TEXT NOT NULL, opponent TEXT NOT NULL,
                PRIMARY KEY (slug, slot), UNIQUE(slug, fighter, opponent))''')

    def connect(self):
        return sqlite3.connect(self.db_file, timeout=8)

    def catalog(self):
        cards = {slug: (sport, card) for slug, (sport, card) in STARTER_CARDS.items()}
        for slug, seed in COVERAGE.items():
            if seed.get('state') and seed.get('category') in AMATEUR_SPORTS:
                cards.setdefault(slug, (seed['category'], dict(
                    name=seed['title'], date=seed['date'], end_date=seed.get('end_date', seed['date']),
                    sport_label=seed['sport'])))
        with closing(self.connect()) as conn:
            for query in ('SELECT slug,sport,event_json FROM amateur_event_pages',
                          "SELECT slug,sport,details FROM desk_event_details WHERE details <> 'null'"):
                for slug, sport, raw in conn.execute(query):
                    cards[slug] = (sport, json.loads(raw))
        today = datetime.now(PACIFIC).date()

        def order(entry):
            card = entry[1][1]
            start = date.fromisoformat(str(card['date']))
            past = date.fromisoformat(str(card.get('end_date', start))) < today
            return past, -start.toordinal() if past else start.toordinal(), card['name']

        return {slug: dict(title=card['name'], sport=card.get('sport_label', AMATEUR_SPORTS[sport]), date=str(card['date']))
                for slug, (sport, card) in sorted(cards.items(), key=order)}

    def saved_event(self, slug):
        with closing(self.connect()) as conn:
            row = conn.execute("SELECT sport,details FROM desk_event_details WHERE slug=? AND details <> 'null'",
                               (slug,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def calendar(self, sport, listed):
        cards = {card['slug']: card for card in listed}
        with closing(self.connect()) as conn:
            for slug, raw in conn.execute("SELECT slug,details FROM desk_event_details WHERE sport=? AND details <> 'null'",
                                         (sport,)):
                card = json.loads(raw)
                if card.get('state', 'ca') != 'ca':
                    continue
                if not card.get('calendar_visible', True):
                    cards.pop(slug, None)
                    continue
                cards[slug] = dict(card, slug=slug, date=date.fromisoformat(card['date']),
                                   end_date=date.fromisoformat(card['end_date']))
        return list(cards.values())

    def lineup(self, slug):
        with closing(self.connect()) as conn:
            row = conn.execute('SELECT lineup FROM desk_event_lineups WHERE slug=?', (slug,)).fetchone()
        return json.loads(row[0]) if row and row[0] is not None else None

    def lineup_counts(self, slugs):
        with closing(self.connect()) as conn:
            return dict(conn.execute('''SELECT slug, json_array_length(lineup) FROM desk_event_lineups
                WHERE lineup IS NOT NULL AND slug IN (SELECT value FROM json_each(?))''', (json.dumps(slugs),)))

    def event(self, slug):
        event = regional_event(self.db_file, slug)
        if not event:
            abort(404)
        lineup = event_bout_lineup(event, cached_amateur_lineup(self.db_file, slug))
        next_number = max((bout['number'] for bout in lineup), default=0) + 1
        promoter_bouts = research_promoter_bouts(event, ((bout['red'], bout['blue']) for bout in lineup))
        lineup.extend(dict(bout, number=number, anchor=f'promoter-bout-{number}')
                      for number, bout in enumerate(promoter_bouts, next_number))
        bouts = []
        for bout in lineup:
            weight = re.search(r'\b(\d+(?:\.\d+)?)\s*(?:lbs?|pounds?)\b', bout['details'], flags=re.I)
            bouts.append((bout['red'], bout['blue'], weight.group(1) if weight else None, bout.get('story_slug')))
        return dict(event, bouts=bouts, lineup=lineup, lineup_final=has_final_lineup(event))

    def numbered_roster(self, slug, pairs):
        # A number remains assigned to exactly one matchup even after edits or a source refresh.
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            slots = {(fighter, opponent): slot for slot, fighter, opponent in
                     conn.execute('SELECT slot,fighter,opponent FROM desk_fighter_slots WHERE slug=?', (slug,))}
            next_slot = max(slots.values(), default=-1) + 1
            # Preserve positions from links issued before stable slots existed.
            original = [(fighter, opponent) for red, blue, _, _ in COVERAGE.get(slug, {}).get('bouts', ())
                        for fighter, opponent in ((red, blue), (blue, red))]
            for pair in [*original, *pairs]:
                if pair not in slots:
                    conn.execute('INSERT INTO desk_fighter_slots VALUES (?,?,?,?)', (slug, next_slot, *pair))
                    slots[pair] = next_slot
                    next_slot += 1
        return {slots[pair]: pair for pair in pairs}

    def revision(self, slug, lineup=False):
        table = 'desk_event_lineups' if lineup else 'desk_event_details'
        with closing(self.connect()) as conn:
            row = conn.execute(f'SELECT revision FROM {table} WHERE slug=?', (slug,)).fetchone()
        return row[0] if row else 0

    def save_lineup(self, slug, rows, revision):
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            found = conn.execute('SELECT revision FROM desk_event_lineups WHERE slug=?', (slug,)).fetchone()
            if (found[0] if found else 0) != revision:
                return False
            conn.execute('''INSERT INTO desk_event_lineups VALUES (?,?,?)
                ON CONFLICT(slug) DO UPDATE SET lineup=excluded.lineup, revision=excluded.revision''',
                         (slug, json.dumps(rows) if rows is not None else None, revision + 1))
        return True

    def save_details(self, slug, sport, card, revision):
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            found = conn.execute('SELECT revision FROM desk_event_details WHERE slug=?', (slug,)).fetchone()
            if (found[0] if found else 0) != revision:
                return False
            conn.execute('''INSERT INTO desk_event_details VALUES (?,?,?,?)
                ON CONFLICT(slug) DO UPDATE SET details=excluded.details, revision=excluded.revision''',
                         (slug, sport, json.dumps(card), revision + 1))
        return True


def lineup_lines(rows):
    return '\n'.join(' | '.join((row['red'], row['blue'], row['details'])).rstrip(' |') for row in rows)


def parse_lineup(raw):
    rows, names = [], set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split('|')]
        if len(parts) not in (2, 3):
            raise ValueError('Use one matchup per line, with a vertical bar between the two fighter names.')
        red, blue = parts[:2]
        details = parts[2] if len(parts) == 3 else ''
        for name in (red, blue):
            if not name or len(name) > 120 or not name.isprintable():
                raise ValueError('Each fighter needs a name of up to 120 characters.')
            if name.casefold() in {'tba', 'tbd', 'to be announced', 'opponent tbd'}:
                raise ValueError('Use both confirmed fighter names before adding a matchup.')
            if name.casefold() in names:
                raise ValueError(f'{name} appears more than once. Each fighter can have one interview matchup per card.')
            names.add(name.casefold())
        if len(details) > 160 or (details and not details.isprintable()):
            raise ValueError('Keep bout details to 160 characters on one line.')
        rows.append(dict(number=len(rows) + 1, red=red, blue=blue, details=details))
        if len(rows) > 100:
            raise ValueError('A lineup can contain up to 100 bouts.')
    if not rows:
        raise ValueError('Enter at least one bout, or choose Use source lineup.')
    return rows


def event_fields(form):
    fields = {key: form.get(key, '').strip() for key in ('name', 'venue', 'date', 'end_date', 'source', 'url', 'details')}
    for key, limit in (('name', 180), ('venue', 240), ('source', 100)):
        if not fields[key] or len(fields[key]) > limit or not fields[key].isprintable():
            raise ValueError(f'Enter a {key} of up to {limit} characters.')
    if len(fields['details']) > 500 or (fields['details'] and not fields['details'].isprintable()):
        raise ValueError('Keep event notes to 500 characters on one line.')
    fields['end_date'] = fields['end_date'] or fields['date']
    try:
        start, end = (date.fromisoformat(fields[key]) for key in ('date', 'end_date'))
        if start > end:
            raise ValueError
    except ValueError:
        raise ValueError('Enter valid event dates. The end date must be on or after the start date.') from None
    fields['date'], fields['end_date'] = start.isoformat(), end.isoformat()
    try:
        location = urlsplit(fields['url'])
        valid = (location.scheme == 'https' and location.hostname and not location.username and not location.password
                 and len(fields['url']) <= 2048 and fields['url'].isprintable()
                 and not any(char.isspace() or char == '\\' for char in fields['url']))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError('Enter the official event’s full HTTPS link.')
    visibility = form.get('visibility', 'listed')
    if visibility not in ('listed', 'unlisted'):
        raise ValueError('Choose a calendar visibility.')
    fields['calendar_visible'] = visibility == 'listed'
    return fields


def register_card_controls(app, cards, require_owner):
    @app.route('/interview-desk/<slug>/lineup', methods=['GET', 'POST'])
    def desk_card_lineup(slug):
        require_owner()
        revision = cards.revision(slug, lineup=True)
        event = cards.event(slug)
        raw = lineup_lines(event['lineup'])
        error = ''
        status = 200
        if request.method == 'POST' and event['lineup_final']:
            error, status = 'Official results are already posted. Your lineup changes were not saved.', 409
        elif request.method == 'POST':
            raw = request.form.get('lineup', '')
            action = request.form.get('action')
            if action not in ('source', 'save'):
                abort(400)
            try:
                rows = None if action == 'source' else parse_lineup(raw)
                if cards.save_lineup(slug, rows, request.form.get('revision', type=int)):
                    flash('Source lineup restored.' if rows is None else 'Bout lineup saved.')
                    return redirect(url_for('interview_desk', event=slug, _anchor='fighters'), code=303)
                error, status = 'Another edit changed this lineup. Reload to compare it with your changes.', 409
            except ValueError as exc:
                error, status = str(exc), 422
        return render_template('local_desk.html', view='lineup', slug=slug, event=event, lineup_text=raw,
                               revision=request.form.get('revision', revision),
                               overridden=cards.lineup(slug) is not None, error=error), status

    @app.route('/interview-desk/events/new', methods=['GET', 'POST'])
    @app.route('/interview-desk/<slug>/details', methods=['GET', 'POST'], endpoint='desk_card_details')
    def desk_card_new(slug=None):
        require_owner()
        revision = cards.revision(slug) if slug else 0
        event = cards.event(slug) if slug else {}
        fields = dict(name=event.get('title',''), venue=event.get('venue',''), date=event.get('date',''),
                      end_date=event.get('end_date',''), url=event.get('official_url',''),
                      source=event.get('source', ''), details=event.get('details') or '',
                      visibility='listed' if event.get('calendar_visible', True) else 'unlisted')
        sport = event.get('category', 'mma')
        error, status = '', 200
        if request.method == 'POST':
            fields = request.form
            sport = event.get('category') or fields.get('sport')
            try:
                if fields.get('action') == 'source':
                    if not slug or slug.startswith('local-'):
                        abort(400)
                    if cards.save_details(slug, sport, None, fields.get('revision', type=int)):
                        flash('Source event details restored.')
                        return redirect(url_for('interview_desk', event=slug), code=303)
                    return render_template('local_desk.html', view='card_details', slug=slug, event=event, fields=fields,
                                           sport=sport, revision=fields.get('revision'), overridden=True,
                                           error='The event changed. Reopen it from the event selector.'), 409
                if sport not in AMATEUR_SPORTS:
                    raise ValueError('Choose MMA or boxing.')
                details = event_fields(fields)
                if event.get('state', 'ca') != 'ca':
                    details.update(state=event['state'], sport_label=event['sport'])
                if not slug:
                    # Names, dates and venues may change; public URLs stay fixed.
                    base = re.sub('[^a-z0-9]+', '-', details['name'].casefold()).strip('-')[:60] or sport
                    slug = 'local-' + base + '-' + fields.get('new_id', '')
                    if not re.fullmatch(r'[a-f0-9]{12}', fields.get('new_id', '')):
                        abort(400)
                if cards.save_details(slug, sport, details, request.form.get('revision', type=int)):
                    flash('Regional event saved.')
                    return redirect(url_for('interview_desk', event=slug), code=303)
                error, status = 'The event was already saved or changed. Reopen it from the event selector.', 409
            except ValueError as exc:
                error, status = str(exc), 422
        return render_template('local_desk.html', view='card_details', slug=request.view_args.get('slug'),
                               event=event, fields=fields, sport=sport, revision=request.form.get('revision', revision),
                               overridden=bool(slug and not slug.startswith('local-') and cards.saved_event(slug)),
                               new_id=request.form.get('new_id') or uuid4().hex[:12], error=error), status

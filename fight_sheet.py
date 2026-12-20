"""Public routes and the first reported edition of Hotdog's Friday Fight Sheet."""

from datetime import date, timedelta

from flask import abort, current_app, redirect, render_template, url_for

from amateur_coverage import event_bout_lineup
from amateur_events import cached_amateur_lineup, regional_event
from friday_editions import read_weekend_edition
from regional_poll_routes import event_poll_views, voting_is_open
from regional_polls import matchup_for


FIRST_EDITION = {
    'friday': '2026-12-11', 'published_on': '2026-12-06', 'updated_on': '2026-12-06',
    'intro': "Sacramento gets the Friday spotlight. On Saturday you can catch club-title MMA in Commerce "
             "or follow the boxing to San Jose and Cudahy. The last stop on this weekend’s sheet is "
             "High Desert Boxing Club in Victorville on Sunday afternoon.",
    'cards': [
        dict(slug='battle-at-the-hive-5', title='Battle at the Hive 5', sport='mma', date='2026-12-11',
             venue='The Hornets Nest at Sacramento State University, Sacramento',
             url='https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr',
             note="Get there for the opener. Jayden Allanach and Ryan Harwell have the first spot at 135 pounds. "
                  "At the other end of the card, John Parreira and Daniel Stonefield meet for the 170-pound club title. "
                  "CAMO lists a 6 p.m. event start.",
             pairs=[('Jayden Allanach', 'Ryan Harwell'), ('John Parreira', 'Daniel Stonefield')]),
        dict(slug='boxing-930577', title='Cudahy Boxing December Show', sport='boxing', date='2026-12-12',
             venue='Bill Greene Sports Complex, Cudahy',
             url='https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930577',
             note="Cudahy Boxing Club takes over the Bill Greene Sports Complex on Clara Street on Saturday "
                  "afternoon. USA Boxing lists the show through 4 p.m., an early option for Southern California fans."),
        dict(slug='mma-ssp-mma-l1919', title='SSP MMA', sport='mma', date='2026-12-12',
             venue='The Compound by Dirt Dog, Commerce', url='https://camomma.org/events/ssp-mma-l1919',
             note="Two club-title matchups to circle on the 5 p.m. card are Andrew Gonzalez against Eden Ibarra "
                  "at 170 pounds and Michael Martinez against Shawnee Buss at 145. Both are booked for three "
                  "three-minute rounds.",
             pairs=[('Andrew Gonzalez', 'Eden Ibarra'), ('Michael Martinez', 'Shawnee Buss')]),
        dict(slug='boxing-692278', title='War In The Bay 2', sport='boxing', date='2026-12-12',
             venue='Stone Boxing, San Jose',
             url='https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692278',
             note="Stone Boxing is staging its first amateur show on East Taylor Street. The host is capping "
                  "the card at 12 bouts. USA Boxing lists a noon–10 p.m. event window. Check with the host "
                  "for the first bell."),
        dict(slug='boxing-930708', title='Annual Boxing Show', sport='boxing', date='2026-12-13',
             venue='High Desert Boxing Club, Victorville',
             url='https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930708',
             note="Sunday’s stop is a gym show. High Desert Boxing Club is hosting at 15411 Village Drive "
                  "from 1 to 5 p.m., so you can catch amateur boxing in the High Desert before dinner."),
    ],
}


def weekend_label(friday):
    start = date.fromisoformat(friday)
    end = start + timedelta(days=2)
    last = str(end.day) if start.month == end.month else f'{end:%B} {end.day}'
    first = f'{start:%B} {start.day}' if start.year == end.year else f'{start:%B} {start.day}, {start.year}'
    return f'{first}–{last}, {end.year}'


def featured_poll(cards):
    """Give open polls priority, then title bouts, keeping issue order for ties."""
    best = None
    best_rank = None
    for card in cards:
        if not card.get('lineup'):
            continue
        event = card['event']
        is_open = voting_is_open(event)
        for bout in card['lineup']:
            matchup = matchup_for(bout['red'], bout['blue'])
            if matchup is None:
                continue
            rank = (is_open, 'title' in (bout.get('details') or '').casefold())
            if best_rank is None or rank > best_rank:
                best_rank = rank
                best = dict(bout=bout, event=event, slug=card['slug'])
    if best:
        bout = best['bout']
        best['poll'] = event_poll_views(best['event'], best['slug'], [bout])[bout['anchor']]
    return best


def register_fight_sheet(app, database_url):
    db_file = app.config['DB_FILE']

    @app.template_filter('sheet_day')
    def sheet_day(value):
        day = date.fromisoformat(value)
        return f'{day:%A}, {day:%B} {day.day}'

    def latest():
        return read_weekend_edition(db_file, database_url) or FIRST_EDITION

    @app.get('/regional/friday')
    def latest_fight_sheet():
        return redirect(url_for('friday_fight_sheet', friday=latest()['friday']))

    @app.get('/regional/friday/<friday>')
    def friday_fight_sheet(friday):
        if friday == FIRST_EDITION['friday']:
            issue = FIRST_EDITION
        else:
            try:
                day = date.fromisoformat(friday)
                if friday != day.isoformat() or day.weekday() != 4:
                    abort(404)
            except ValueError:
                abort(404)
            issue = read_weekend_edition(db_file, database_url, friday)
            if not issue:
                abort(404)

        feed = current_app.extensions.get('regional_interview_feed')
        interviews = {}
        if feed:
            for story in feed():
                interviews.setdefault(story['event_slug'], story)
        cards = []
        for filed in issue['cards']:
            slug = filed['slug']
            event = regional_event(db_file, slug)
            if event and not event['calendar_visible']:
                continue
            card = dict(filed, event=event, interview=interviews.get(slug))
            if event:
                card['rescheduled'] = event['date'] != filed['date']
                if not card['rescheduled']:
                    official = cached_amateur_lineup(db_file, slug)
                    card['lineup'] = event_bout_lineup(event, official)
                    if filed.get('pairs') and (official is not None or 'archived_lineup' in event):
                        pairs = {frozenset((bout['red'], bout['blue'])) for bout in card['lineup']}
                        card['lineup_changed'] = any(frozenset(pair) not in pairs for pair in filed['pairs'])
            cards.append(card)
        return render_template('fight_sheet.html', issue=issue, cards=cards, weekend=weekend_label(friday),
                               featured=featured_poll(cards), share_path=url_for('friday_fight_sheet', friday=friday))

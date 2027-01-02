import json
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from amateur_events import (
    NEW_REGIONAL_STATES, brief_submission_cards, cached_amateur_events, calendar_horizon,
    parse_usa_boxing, refresh_regional_boxing,
)
from amateur_coverage import ARTICLES_BY_EVENT
from app import create_app
from regional_map import event_location
from regional_sources import REGIONAL_STATES


class RegionalStateTests(TestCase):
    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.client = create_app(self.db, discussion_database_url='').test_client()

    def test_state_pages_keep_their_sport_and_confirmed_rosters(self):
        catalog = brief_submission_cards(self.db)
        for state, name in NEW_REGIONAL_STATES.items():
            with self.subTest(state=state):
                for sport in ('mma', 'boxing'):
                    calendar = self.client.get(f'/regional/{sport}?state={state}')
                    self.assertEqual(calendar.status_code, 200)
                    html = BeautifulSoup(calendar.data, 'html.parser')
                    self.assertEqual(html.h1.get_text(strip=True), name + ' Regional Fights')
                    self.assertEqual(html.main['data-regional-state'], state)
                    self.assertEqual(html.select_one('.site-nav [data-destination="fight_map"]')['href'], '/regional')
                    self.assertIsNone(html.select_one('.regional-sports a[href="/regional"]'))
                    self.assertIn('state=' + state, html.select_one('[data-calendar-sport="boxing"]')['href'])
                slugs = [slug for slug in catalog if slug.startswith(state + '-')]
                self.assertTrue(slugs)
                for slug in slugs:
                    response = self.client.get('/regional/events/' + slug)
                    self.assertEqual(response.status_code, 200)
                    html = BeautifulSoup(response.data, 'html.parser')
                    sport = html.main['data-sport']
                    self.assertEqual(html.select_one('[data-back]')['href'], f'/regional/states/{state}?sport={sport}')
                    self.assertNotIn('None lb', html.get_text())
                    lineup = html.select('.amateur-bout-list .bout-fighters')
                    self.assertEqual([b.get_text(' ', strip=True) for b in lineup],
                                     [f'{red} vs. {blue}' for red, blue, *_ in catalog[slug]['bouts']])

    def test_boxing_import_window_and_unavailable_source(self):
        today = date(2026, 12, 8)
        self.assertEqual(calendar_horizon(today), date(2027, 4, 8))
        self.assertEqual(calendar_horizon(date(2026, 10, 30)), date(2027, 2, 28))

        def source(state):
            if state != 'or':
                return []
            return [dict(slug=slug, category='boxing', state=state, name=slug, venue='Portland, OR',
                         url='https://example.org/card', source='USA Boxing', date=start, end_date=end)
                    for slug, start, end in [('ongoing', '2026-12-07', '2026-12-09'),
                                              ('boundary', '2027-04-08', '2027-04-08'),
                                              ('outside', '2027-04-09', '2027-04-09')]]

        with patch('amateur_events.datetime') as clock, patch('amateur_events.fetch_state_boxing', side_effect=source):
            clock.now.return_value = datetime.combine(today, datetime.min.time())
            self.assertEqual(refresh_regional_boxing(self.db)['or-usab'], 2)
        with patch('amateur_events.fetch_state_boxing', side_effect=OSError()):
            self.assertIsNone(refresh_regional_boxing(self.db)['or-usab'])
        self.assertEqual({c['slug'] for c in cached_amateur_events(self.db)['or-usab']}, {'ongoing', 'boundary'})
        self.assertEqual(parse_usa_boxing('<p>No events match this search criteria.</p>', 'UT'), [])
        with self.assertRaises(ValueError):
            parse_usa_boxing('<p>Service unavailable</p>', 'UT')

    def test_state_page_orders_new_coverage_and_uses_event_anchors(self):
        event_path = '/regional/events/battle-at-the-hive-5'
        added = {
            slug: dict(title=slug, type='Feature', body='Example public story.',
                       published_on='2026-12-10', published_at=f'2026-12-10T{hour}:00:00+00:00')
            for slug, hour in [('earlier-story', '15'), ('later-story', '20')]
        }
        with patch.dict(ARTICLES_BY_EVENT['battle-at-the-hive-5'], added, clear=True):
            state = BeautifulSoup(self.client.get('/regional/states/ca?sport=mma').data, 'html.parser')
            self.assertEqual(state.main['data-sport'], 'mma')
            stories = json.loads(state.select_one('#regional-state-data').string)['stories']
            picked = [story for story in stories if story['link'].startswith(event_path)]
            self.assertEqual([story['title'] for story in picked], ['later-story', 'earlier-story'])
            for entry in picked:
                self.assertEqual(entry['eventPath'], event_path)
                self.assertEqual(entry['link'], f"{event_path}/stories/{entry['title']}")
                self.assertFalse(entry['interview'])
                path, anchor = entry['onCard'].split('#')
                card = BeautifulSoup(self.client.get(path).data, 'html.parser')
                self.assertEqual(card.find(id=anchor).h3.get_text(strip=True), entry['title'])

        for path in ['/regional/states/xx', '/regional/states/ca?sport=invalid']:
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_editorial_interviews_keep_their_story_links_in_the_interviews_tab(self):
        slug = 'battle-at-the-hive-5'
        stories = {key: dict(title=key, type=kind, body='Sample', published_on='2026-12-10')
                   for key, kind in [('coach', 'Coach interview'), ('guest', 'Q&A'), ('feature', 'Feature')]}
        with patch.dict(ARTICLES_BY_EVENT[slug], stories, clear=True):
            page = BeautifulSoup(self.client.get('/regional/states/ca?coverage=interviews').data, 'html.parser')
        self.assertEqual([button['data-coverage'] for button in page.select('#stories [data-coverage]')],
                         ['articles', 'interviews'])
        rows = json.loads(page.select_one('#regional-state-data').string)['stories']
        prefix = '/regional/events/' + slug
        interviews = [row for row in rows if row['eventPath'] == prefix and row['interview']]
        self.assertCountEqual([row['title'] for row in interviews], ['coach', 'guest'])
        for row in interviews:
            self.assertEqual(row['onCard'], prefix + '#' + row['title'])
            self.assertEqual(row['link'], prefix + '/stories/' + row['title'])

    def test_state_page_offers_two_sports_and_defaults_to_mma(self):
        for query, sport in [('', 'mma'), ('?sport=all', 'mma'), ('?sport=boxing', 'boxing')]:
            with self.subTest(query=query):
                response = self.client.get('/regional/states/ca' + query)
                self.assertEqual(response.status_code, 200)
                page = BeautifulSoup(response.data, 'html.parser')
                self.assertEqual([button['data-filter'] for button in page.select('[data-filter]')],
                                 ['mma', 'boxing'])
                self.assertEqual(page.select_one('[data-filter][aria-pressed="true"]')['data-filter'], sport)
                self.assertEqual(page.main['data-sport'], sport)
                self.assertIsNone(page.select_one('#storiesJump, #pastJump, a[href="/regional/friday"]'))
                self.assertIsNotNone(page.select_one('#eventsJump[aria-controls="events"]'))

    def test_state_page_limits_views_and_falls_back_to_map_for_old_links(self):
        for view, expected in [('poster', 'map'), ('city', 'city')]:
            with self.subTest(view=view):
                response = self.client.get('/regional/states/ca?view=' + view)
                page = BeautifulSoup(response.data, 'html.parser')
                self.assertEqual([button.get_text(strip=True) for button in page.select('#fight-views button')],
                                 ['National map', 'City schedule'])
                self.assertEqual(page.select_one('#canvas')['data-view'], expected)
                self.assertEqual(page.select_one('#fight-views [aria-pressed=true]')['data-view-option'], expected)
                self.assertIsNone(page.select_one('#statePoster'))

    def test_state_map_uses_upcoming_calendar_locations(self):
        calendars = {
            'mma': [dict(name='Burbank card', date='2026-12-19', venue='Burbank Marriott · Burbank, CA',
                         url='https://example.org/events/burbank', source='Test calendar'),
                    dict(name='Past card', date='2026-12-15', venue='Los Angeles, CA',
                         url='https://example.org/events/past', source='Test calendar'),
                    dict(name='Ongoing card', date='2026-12-15', end_date='2026-12-17',
                         venue='San Jose, CA', url='https://example.org/events/ongoing',
                         source='Test calendar')],
            'boxing': [dict(name='Carson card', date='2026-12-20', venue='Carson, CA',
                            url='https://example.org/events?EventID=4567', source='Test calendar')],
        }
        with patch('app.datetime') as clock, patch('app.cached_amateur_events', return_value=calendars):
            clock.now.return_value = datetime(2026, 12, 16)
            page = BeautifulSoup(self.client.get('/regional/states/ca').data, 'html.parser')
        edition = json.loads(page.select_one('#regional-state-data').string)
        events = {event['title']: event for event in edition['events']}
        self.assertEqual(edition['mapFrom'], '2026-12-16')
        burbank = events['Burbank card']
        self.assertEqual((burbank['sport'], burbank['city'], burbank['day']), ('mma', 'Burbank', '2026-12-19'))
        self.assertAlmostEqual(burbank['x'], 146.6, places=0)
        self.assertAlmostEqual(burbank['y'], 351.8, places=0)
        self.assertEqual(events['Carson card']['city'], 'Carson')
        self.assertNotIn('Past card', events)
        self.assertNotIn('x', events['Ongoing card'])
        past = {event['title']: event for event in edition['pastEvents']}
        self.assertIn('Past card', past)
        self.assertNotIn('Ongoing card', past)
        self.assertFalse(any('x' in event or 'y' in event for event in past.values()))
        self.assertEqual(page.select_one('[data-period][aria-pressed="true"]')['data-period'], 'upcoming')
        self.assertTrue(any(story['eventPath'] == '/regional/events/battle-at-the-hive-5'
                            for story in edition['stories']))

    def test_past_events_include_saved_pages_after_calendar_expiry_and_sort_by_end(self):
        card = dict(state='or', date='2026-05-12', venue='Portland, OR',
                    url='https://example.org/meet', source='Test')
        rows = [
            ('old-mma', 'mma', card),
            ('old-boxing', 'boxing', dict(card, date='2026-05-10', end_date='2026-05-13')),
            ('old-withdrawn', 'mma', dict(card, calendar_visible=False)),
            ('old-duplicate', 'mma', dict(card, duplicate_of='old-mma')),
            ('old-elsewhere', 'mma', dict(card, state='wa')),
            ('old-undated', 'mma', dict(card, date='')),
            ('old-future', 'mma', dict(card, date='2027-01-15')),
        ]
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executemany('INSERT INTO amateur_event_pages VALUES (?,?,?)',
                             [(slug, sport, json.dumps(dict(row, name=slug))) for slug, sport, row in rows])
        with patch('app.datetime') as clock:
            clock.now.return_value = datetime(2026, 12, 16)
            page = BeautifulSoup(self.client.get('/regional/states/or?sport=boxing&events=past').data, 'html.parser')
        self.assertIsNone(page.select_one('#storiesJump, #pastJump'))
        self.assertIsNotNone(page.select_one('#events [data-period="past"][aria-controls="eventList"] span'))
        self.assertEqual(page.select_one('#eventsTitle').get_text(strip=True), 'Past events')
        self.assertEqual(page.select_one('[data-period][aria-pressed="true"]')['data-period'], 'past')
        edition = json.loads(page.select_one('#regional-state-data').string)
        past = [event for event in edition['pastEvents'] if event['title'].startswith('old-')]
        self.assertEqual([(e['title'], e['sport']) for e in past], [('old-boxing', 'boxing'), ('old-mma', 'mma')])
        for event in past:
            self.assertEqual(self.client.get(event['link']).status_code, 200)

    def test_archive_honors_withdrawals_and_reschedules_over_older_california_listings(self):
        card = dict(name='Old card', date='2026-04-15', venue='Sacramento, CA',
                    url='https://example.org/event', source='Test')
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executemany('INSERT INTO amateur_event_pages VALUES (?, "mma", ?)', [
                ('battle-at-the-hive-5', json.dumps(dict(card, calendar_visible=False))),
                ('rescheduled', json.dumps(card)), ('withdrawn', json.dumps(card)), ('moved', json.dumps(card)),
            ])
        store = Mock()
        store.cards.return_value = {
            'rescheduled': ('mma', dict(card, state='ca', date='2027-01-02')),
            'withdrawn': ('mma', dict(card, state='ca', calendar_visible=False)),
            'moved': ('mma', dict(card, state='or')),
        }
        store.lineups.return_value = store.articles.return_value = {}
        with patch.dict(self.client.application.extensions, nationwide=store), patch('app.datetime') as clock:
            clock.now.return_value = datetime(2026, 12, 16)
            page = BeautifulSoup(self.client.get('/regional/states/ca?events=past').data, 'html.parser')
        edition = json.loads(page.select_one('#regional-state-data').string)
        self.assertFalse(any(event['link'].endswith(('/battle-at-the-hive-5', '/rescheduled', '/withdrawn', '/moved'))
                             for event in edition['pastEvents']))
        self.assertEqual(sum(event['link'].endswith('/rescheduled') for event in edition['events']), 1)

    def test_unf_37_archive_uses_the_page_with_the_lineup_and_interviews(self):
        alias = 'registry-d8c4681c-136b-496b-9542-3f9d33669228'
        official = '/regional/events/mma-unf-37-mv5sus8m'
        listing = dict(name='UpNext Fighting 37', date='2026-12-19', state='ca',
                       venue='Burbank Marriott, Burbank, CA', url='https://example.org/event', source='Test')
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT INTO amateur_event_pages VALUES (?, "mma", ?)', (alias, json.dumps(listing)))
        with patch('app.datetime') as clock:
            clock.now.return_value = datetime(2026, 12, 20)
            page = BeautifulSoup(self.client.get('/regional/states/ca?events=past').data, 'html.parser')
        past = json.loads(page.select_one('#regional-state-data').string)['pastEvents']
        self.assertEqual([e['link'] for e in past if e['title'] in ('UpNext Fighting 37', 'UNF 37')], [official])
        response = self.client.get('/regional/events/' + alias)
        self.assertEqual((response.status_code, response.location), (301, official))

    def test_map_city_matching_uses_the_event_state(self):
        self.assertEqual(event_location('id', 'Idaho', 'Idaho Central Arena, Boise, ID')[0], 'Boise')
        self.assertEqual(event_location('fl', 'Florida', 'Miami, FL (venue TBA)')[0], 'Miami')
        self.assertEqual(event_location('ca', 'California', 'Fresno Fair Grounds · 1121 S. Chance Ave, CA')[0], 'Fresno')
        self.assertIsNone(event_location('il', 'Illinois', 'The Arena, Springfield, MO'))
        self.assertIsNone(event_location('ca', 'California', 'Venue to be announced'))

    def test_undated_boxing_listing_does_not_discard_other_events(self):
        html = '''<div class="card-body">
          <h4 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=10">Undated card</a></h4>
          <p>(New York, NY)</p>
          <h4 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=11">Dated card</a></h4>
          <p>12/11/2026 (5:00:00 PM - 11:00:00 PM) (New York, NY)</p>
        </div>'''
        cards = parse_usa_boxing(html, 'NY')
        self.assertEqual([(card['name'], card['date']) for card in cards], [('Dated card', '2026-12-11')])

    def test_pilot_states_show_events_and_bouts_reach_research_catalog(self):
        self.assertEqual(set(REGIONAL_STATES), {
            'ca', 'nv', 'or', 'wa', 'id', 'ut', 'az', 'tx', 'fl', 'mn', 'mo', 'nj', 'oh', 'pa', 'co', 'ga',
        })
        for state, sport, slug, count in (
                ('tx', 'mma', 'tx-elevate-fight-night-23', 14),
                ('fl', 'boxing', 'fl-probox-kissimmee-2026-12-12', 4),
                ('mn', 'mma', 'mn-ignite-fights-115', 32),
                ('mo', 'mma', 'mo-fac-37', 6),
                ('nj', 'mma', 'nj-cffc-163', 13),
                ('oh', 'mma', 'oh-penguin-city-13', 12),
                ('pa', 'mma', 'pa-247-mma-at-the-venue-9', 1),
                ('co', 'mma', 'co-colorado-combat-club-35', 3),
                ('ga', 'mma', 'ga-nfc-195', 0)):
            with self.subTest(state=state), patch('app.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 8)
                page = BeautifulSoup(self.client.get(f'/regional/{sport}?state={state}').data, 'html.parser')
                self.assertIsNotNone(page.select_one(f'[data-event-slug="{slug}"] .event-links a'))
                self.assertNotIn('calendar sources', page.get_text(' ', strip=True))
                details = BeautifulSoup(self.client.get('/regional/events/' + slug).data, 'html.parser')
                self.assertEqual(len(details.select('.amateur-bout-list li')), count)
                catalog = brief_submission_cards(self.db)
                if count:
                    self.assertIsNotNone(details.find('time', datetime='2026-12-08'))
                    self.assertEqual(len(catalog[slug]['bouts']), count)
                else:
                    self.assertNotIn(slug, catalog)

        catalog = brief_submission_cards(self.db)
        self.assertEqual(len(catalog['nv-lfa-248']['bouts']), 12)
        self.assertNotIn('mn-throne-mma-2027-03-05', catalog)

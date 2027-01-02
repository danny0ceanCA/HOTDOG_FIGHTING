from datetime import date, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import PACIFIC
from app import create_app
from eastern_calendars import READERS, URLS
from nationwide import DAY, NationwideStore, detroit_cards, process_one, save_scan, scan, wake_promoter_cards
from northwest_cards import WFC_202
from tests.test_emerald_queen import VENUE
from tests.test_western_calendar_recovery import TUFF


class CalendarRepairs(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(self.folder / 'cards.db', sqlite=True)
        self.store.initialize()
        self.today = date(2027, 1, 1)
        self.now = int(datetime(2027, 1, 1, 10, tzinfo=PACIFIC).timestamp())
        self.enterContext(patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='0', OPENAI_API_KEY=''))
        self.enterContext(patch('nationwide.editorial_request', return_value=None))
        self.card = dict(name='Example MMA', state='tx', category='mma', date='2027-01-08',
                         venue='Test, TX', source='Example', url='https://example.org/show')

    def check(self):
        return self.store.lineup_checks(slug='example')['example']

    def test_lineup_date_is_not_calendar_refresh_or_failed_attempt(self):
        save_scan(self.store, 'fixture', {'example': self.card}, self.now)
        self.assertFalse(self.store.lineup_checks(state='tx'))
        with patch('nationwide.fetch_html', side_effect=['<p>Card to be announced</p>', TimeoutError()]):
            process_one(self.store, now=self.now)
            self.assertEqual(self.check(), dict(checked='2027-01-01', failed=None, status='awaiting'))
            process_one(self.store, now=self.now + DAY)
            self.assertEqual(self.check(), dict(checked='2027-01-01', failed='2027-01-02', status='failed'))
        with patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bea Blue', 'MMA')]):
            process_one(self.store, now=self.now + 2 * DAY)
        self.assertEqual(self.check(), dict(checked='2027-01-03', failed=None, status='verified'))
        with patch('nationwide.fetch_html', return_value='<title>Access denied</title>'):
            process_one(self.store, now=self.now + 3 * DAY)
        self.assertEqual(self.check(), dict(checked='2027-01-03', failed='2027-01-04', status='failed'))
        self.assertEqual(self.store.lineup('example')[0]['red'], 'Alice Red')
        save_scan(self.store, 'fixture', {'example': dict(self.card, date='2027-01-10')}, self.now + 4 * DAY)
        self.assertFalse(self.store.lineup_checks(state='tx'))
        self.assertIsNone(self.store.lineup('example'))

    def test_verified_bouts_and_failed_recheck_are_visible_on_event_and_state(self):
        from nationwide import curated_cards
        card = next(c for c in curated_cards(self.today) if c['slug'] == WFC_202)
        save_scan(self.store, 'existing-cards', {WFC_202: card}, self.now)
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_cards SET next_check=?,status='waiting-lineup'", (self.now + DAY,))
        self.assertEqual(wake_promoter_cards(self.store, self.now, self.today), 1)
        with patch('nationwide.fetch_source', side_effect=[('', VENUE), TimeoutError()]):
            process_one(self.store, now=self.now)
            process_one(self.store, now=self.now + DAY)
        app = create_app(self.folder / 'news.db', discussion_database_url='')
        app.extensions['nationwide'] = self.store
        client = app.test_client()
        event = BeautifulSoup(client.get('/regional/events/' + WFC_202).data, 'html.parser')
        label = event.select_one('[data-lineup-status]').get_text(' ', strip=True)
        self.assertIn('Last checked January 1, 2027', label)
        self.assertIn('Check failed January 2, 2027', label)
        self.assertEqual(len(event.select('.amateur-bout-list li')), 9)
        with patch('app.datetime') as clock:
            clock.now.return_value = datetime(2027, 1, 2)
            state = BeautifulSoup(client.get('/regional/states/wa?sport=boxing').data, 'html.parser')
        events = json.loads(state.select_one('#regional-state-data').string)['events']
        entry, = [row for row in events if row['link'].endswith(WFC_202)]
        self.assertEqual((entry['bouts'], entry['lineup']['failed']), ('9 bouts', '2027-01-02'))

    def test_registry_owned_promoter_slug_survives_repeated_checks(self):
        slug = 'nv-event-bf6380e36cfa3a3ba9'
        original = dict(self.card, state='nv', name='Tuff-N-Uff 160', date='2027-01-24',
                        source='Combat Registry', url='https://combatreg.com/events/Tuff-N-Uff-160')
        save_scan(self.store, 'combat-registry', {slug: original}, self.now)
        with patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bea Blue', 'MMA')]):
            process_one(self.store, now=self.now)
        with patch('nationwide.fetch_html', side_effect=[TimeoutError(), TUFF, TUFF]):
            for _ in range(3):
                scan(self.store, today=self.today, only_source='nv: Tuff-N-Uff')
                self.assertEqual(self.store.cards(), {slug: ('mma', original)})
                self.assertEqual(self.store.lineup(slug)[0]['red'], 'Alice Red')

    def test_two_divisions_keep_the_promoter_event_and_require_both_lineups(self):
        from nationwide import curated_cards, public_lineup
        slug = 'tx-peak-fighting-56'
        seed = next(c for c in curated_cards(self.today) if c['slug'] == slug)
        division = dict(seed, name='PFC 56 Amateur Series', venue='Comerica Center',
                        url=seed['lineup_sources'][-1][1], source='Combat Registry')
        save_scan(self.store, 'combat-registry', {slug: division}, self.now)
        app = create_app(self.folder / 'news.db', discussion_database_url='')
        app.extensions['nationwide'] = self.store
        page = BeautifulSoup(app.test_client().get('/regional/events/' + slug).data, 'html.parser')
        self.assertEqual(page.find('h1').get_text(strip=True), seed['name'])
        self.assertIn('Fifth Third Arena', page.select_one('.event-when-where').get_text())
        header = '''<table><tr><th>Location:</th><td>Frisco, Texas United States</td></tr>
            <tr><th>Date/Time:</th><td>January 23, 2027 5:00 PM +00:00</td></tr></table>'''
        pair = '''<div class="event--basic-fight"><a href="/fighters/a">Alice Red</a>
            <a href="/fighters/b">Bea Blue</a></div>'''
        first = header + pair + '<div class="event--basic-fight"><a href="/fighters/e">No Opponent</a></div>'
        second = header + pair + pair.replace('Alice Red', 'Carla Red').replace('Bea Blue', 'Dana Blue')
        with patch('nationwide.fetch_html', side_effect=[first, second, first, TimeoutError()]):
            process_one(self.store, now=self.now)
            self.assertEqual(len(self.store.lineup(slug)), 2)
            process_one(self.store, now=self.now + DAY)
            self.assertEqual(len(self.store.lineup(slug)), 2)
            self.assertEqual(self.store.lineup_checks(slug=slug)[slug]['status'], 'failed')
        for bad in (header, second.replace('January 23', 'January 22'), second.replace('Dana Blue', 'Bea Blue')):
            with patch('nationwide.fetch_html', side_effect=[first, bad]), self.assertRaises(ValueError):
                public_lineup(slug, seed)
        save_scan(self.store, 'existing-cards', {slug: seed}, self.now + 2 * DAY)
        self.assertEqual(len(self.store.lineup(slug)), 2)
        row = {k: v for k, v in division.items() if k != 'slug'}
        with patch('nationwide.time', return_value=self.now + 3 * DAY), patch('nationwide.fetch_html', return_value=''), \
                patch('nationwide.registry_links', return_value={'x': ()}), \
                patch('nationwide.registry_card', return_value=row):
            scan(self.store, today=self.today, only_source='combat-registry')
        self.assertEqual(self.store.cards()[slug][1]['name'], seed['name'])

    @patch('nationwide.fetch_html')
    def test_visit_detroit_reads_only_current_official_motorcity_details(self, fetch):
        index = 'https://visitdetroit.com/sitemaps-1-event-default-1-sitemap.xml'
        detail = 'https://visitdetroit.com/events/motorcity-cage-night-xxviii/'
        body = '<url><loc>https://visitdetroit.com/events/concert/</loc></url>'
        body += '<url><loc>https://other.test/events/motorcity-cage-night/</loc></url>'
        fetch.return_value = f'<urlset>{body}</urlset>'
        self.assertEqual(list(detroit_cards(index)), [])
        fetch.assert_called_once_with(index)
        fetch.return_value = '<html><p>Loading...</p></html>'
        with self.assertRaises(ValueError):
            list(detroit_cards(index))
        fetch.return_value = f'<urlset>{body}<url><loc>{detail}</loc></url></urlset>'
        with patch('nationwide.promoter_cards', return_value=[]) as read:
            self.assertEqual(list(detroit_cards(index)), [])
            read.assert_called_once_with('mi', 'Visit Detroit', detail, mma_names='')

    def test_sparta_checks_date_attributes_across_year_boundary(self):
        label = 'Sparta Sports and Entertainment'
        row = '''<article class="tribe-events-calendar-list__event">
            <h4><a href="https://nationalwesterncenter.com/event/sparta-115/">Sparta 115</a></h4>
            <time datetime="2027-02-05"><span class="tribe-event-date-start">February 5</span></time>
            <span class="tribe-events-calendar-list__event-venue-title">Livestock Center CoBank Arena</span>
            <span class="tribe-events-calendar-list__event-venue-address">Drive, Denver, CO, United States</span></article>'''
        detail = '''<h2>Sparta 115</h2><a href="https://www.spartase.com/">Site</a>
            <abbr class="tribe-events-start-date" title="2027-02-05">February 5</abbr>'''
        with patch('eastern_calendars.fetch_source', return_value=('', detail)):
            card, = READERS[label]('co', label, URLS[label], row)
            self.assertEqual(card['date'], '2027-02-05')
            for invalid in [row.replace('2027', '2028'), row.replace('February 5', 'February 4')]:
                with self.assertRaises(ValueError):
                    list(READERS[label]('co', label, URLS[label], invalid))

    def test_new_combat_night_rows_require_consistent_date_and_city(self):
        row = '''<div class="ev-r"><a class="ev-p">
            <img src="assets/posters/cn-orlando-2027-01-23-portrait-800.webp"></a>
            <span class="ev-d">Sat, Jan 23</span><span class="ev-c">Orlando</span>
            <span class="ev-v">The Beacham</span></div>'''
        url = 'https://www.combatnight.com/'
        card, = READERS['Combat Night']('fl', 'Combat Night', url, row)
        self.assertEqual((card['venue'], card['date']), ('The Beacham, Orlando, FL', '2027-01-23'))
        for bad in [row.replace('orlando', 'miami'), row.replace('Jan 23', 'Jan 24')]:
            with self.assertRaises(ValueError):
                list(READERS['Combat Night']('fl', 'Combat Night', url, bad))

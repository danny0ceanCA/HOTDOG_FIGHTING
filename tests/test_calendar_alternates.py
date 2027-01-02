from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from eastern_calendars import MVP_URL, SPARTA_FEED, boxlab
from nationwide import scan
from nationwide_store import NationwideStore
from regional_mma_sources import LSAC_FEED


class CalendarAlternatesTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = NationwideStore(Path(temp.name) / 'events.db', sqlite=True)
        self.store.initialize()

    def check(self, key, backup_url, data):
        with patch('nationwide.fetch_html', side_effect=['<p>Loading</p>', json.dumps(data)]) as fetch:
            scan(self.store, today=date(2027, 1, 1), only_source=key)
        self.assertEqual(fetch.call_args.args, (backup_url,))
        with self.store.transaction() as db:
            return db('SELECT status,count FROM nationwide_scans WHERE source=?', (key,)).fetchone()

    def test_louisiana_verifies_feed_identity_and_keeps_last_good_card(self):
        key = 'la: Louisiana State Athletic Commission'
        page = dict(id=591, link='https://lsacomm.com/new-result/events-list/', status='publish',
                    content=dict(rendered='''<h2>Upcoming Events</h2><table><tr><th>Date</th><th>Event Name</th>
                      <th>Location</th><th>Year</th><th>Event Type</th></tr>
                      <tr><td>January 9, 2027</td><td>Fight Night</td><td>Scott</td><td>2027</td>
                      <td>MMA</td></tr></table>'''))
        for _ in range(2):
            self.assertEqual(self.check(key, LSAC_FEED, page), ('fallback: LSAC events feed', 1))
        for invalid in (dict(page, link='https://lsacomm.com/results/'), dict(page, status='draft'),
                        dict(page, content=dict(rendered='<p>Loading</p>'))):
            self.assertEqual(self.check(key, LSAC_FEED, invalid), ('unsupported-markup', None))
        self.assertEqual(len(self.store.cards()), 1)

    def test_sparta_backup_checks_venue_promoter_and_feed_completeness(self):
        key = 'co: Sparta Sports and Entertainment'
        row = dict(title='Sparta 115', url='https://nationalwesterncenter.com/event/sparta-115/',
                   status='publish', hide_from_listings=False, is_virtual=False, timezone='America/Denver',
                   start_date='2027-02-05 00:00:00', end_date='2027-02-05 23:59:59',
                   website='https://www.spartase.com/',
                   venue=dict(id=13548, venue='Livestock Center CoBank Arena', city='Denver', state='CO'))
        feed = dict(events=[row], total=1, total_pages=1)
        for _ in range(2):
            self.assertEqual(self.check(key, SPARTA_FEED, feed), ('fallback: National Western Center feed', 1))
        for invalid in (dict(feed, total=3), dict(feed, events=[dict(row, website='https://other.test/')]),
                        dict(feed, events=[dict(row, venue=dict(row['venue'], state='CA'))])):
            self.assertEqual(self.check(key, SPARTA_FEED, invalid), ('unsupported-markup', None))
        self.assertEqual(len(self.store.cards()), 1)

    @patch('eastern_calendars.fetch_source')
    def test_boxlab_matches_new_mvp_links_without_creating_second_arizona_card(self, fetch):
        html = '''<article class="eventlist-event--upcoming">
          <a class="eventlist-title-link" href="/new-events-1/mvp-08">MVP-08 on ESPN!</a>
          <time class="event-date">February 5, 2027</time></article>'''
        url = MVP_URL + '/mvpw-08-jones-vs-hermans-2027-02-05'
        page = f'''<main><article data-series="mvpw" data-reveal="fade">
          <a aria-label="Jones vs Hermans" href="{url}"></a><span>Boxing</span>
          <p><span>FEB 5</span><span>FRI</span></p><a href="{url}">Jones vs Hermans</a>
          <p>AVA Amphitheater at Casino del Sol · Tucson, Arizona</p></article></main>'''
        fetch.return_value = (MVP_URL, page)
        args = 'fl', 'BoxLab Promotions', 'https://www.boxlabpromotions.com/new-events-1'
        card, = boxlab(*args, html)
        fetch.assert_called_once_with(MVP_URL, ('mostvaluablepromotions.com',))
        self.assertEqual((card['slug'], card['url']), ('az-event-3475804ac7912304a2', url))
        self.assertEqual(card['venue'], 'AVA Amphitheater at Casino del Sol, Tucson, AZ')
        self.assertFalse(list(boxlab(*args, html.replace('MVP-08', 'MVP-09'))))
        self.assertFalse(list(boxlab(*args, html.replace('5, 2027', '6, 2027'))))
        short = url.removesuffix('-2027-02-05')
        undated = page.replace(url, short).replace('</main>', f'''<article>
            <a href="{short}">Jones vs Hermans</a><p>FEB 5 FRI · 2027</p></article></main>''')
        fetch.return_value = (MVP_URL, undated)
        second, = boxlab(*args, html)
        self.assertEqual((second['slug'], second['url']), (card['slug'], short))
        for wrong in (page.replace('FEB 5', 'FEB 4'), page.replace(url, 'https://other.test/')):
            fetch.return_value = (MVP_URL, wrong)
            with self.assertRaises(ValueError):
                list(boxlab(*args, html))

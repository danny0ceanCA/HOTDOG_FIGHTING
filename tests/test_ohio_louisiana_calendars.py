from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import URLError

from eastern_calendars import MADE_MEN_BACKUP, READERS, URLS, made_men_schedule
from nationwide import scan
from nationwide_store import NationwideStore
from regional_calendar_readers import already_listed
from regional_mma_sources import COMMISSION_TABLES, commission_cards
from regional_sources import REGIONAL_SOURCES


PROMOTERS = dict(REGIONAL_SOURCES['oh'].promoters)
MADE_MEN = 'Made Men Promotions'
BACKUP = '''<div class="organization-description">Made Men Promotions has 1 upcoming event(s)</div>
    <div id="upcoming_tab"><table><tr itemtype="http://schema.org/Event">
    <td><meta itemprop="startDate" content="2027-02-13T00:00:00+00:00">
    <div class="calendar-date">Feb 13 2027</div></td>
    <td><a href="/events/Made-Men-Promotions-Live-MMA-115970" itemprop="url">
    <span itemprop="name">Made Men Promotions - Live MMA</span></a></td>
    <td itemprop="location">Casino, New Cumberland, West Virginia, United States</td></tr></table></div>'''


class OhioCalendarTests(TestCase):
    @patch('eastern_calendars.fetch_source')
    def test_primary_made_men_reader_does_not_call_backup_for_a_valid_schedule(self, detail):
        detail.return_value = ('', '<h1>Live MMA</h1><p>Penguin City, Youngstown, OH 44503</p>')
        fetch = Mock(return_value='''<div class="wixui-repeater"><div role="listitem">
            <h2>Live MMA</h2>January 9, 2027<a href="/eventdetails/live">Tickets</a></div></div>''')
        card, = made_men_schedule('oh', MADE_MEN, URLS[MADE_MEN], fetch)
        self.assertEqual((card['source'], card['date']), (MADE_MEN, '2027-01-09'))
        fetch.assert_called_once_with(URLS[MADE_MEN])

    def test_made_men_backup_after_dns_failure_never_imports_wv_or_archived_ohio(self):
        ohio = BACKUP.replace('New Cumberland, West Virginia', 'Youngstown, Ohio')
        archive = ohio.replace('upcoming_tab', 'recent_tab')
        fetch = Mock(side_effect=[URLError('DNS'), BACKUP + archive])
        marker = Mock()
        self.assertEqual(made_men_schedule('oh', MADE_MEN, URLS[MADE_MEN], fetch, on_fallback=marker), [])
        marker.assert_called_once_with('Sherdog')
        self.assertEqual(fetch.call_args.args, (MADE_MEN_BACKUP,))
        card, = made_men_schedule('oh', MADE_MEN, URLS[MADE_MEN], Mock(side_effect=[URLError('DNS'), ohio]))
        self.assertEqual((card['state'], card['date'], card['source']), ('oh', '2027-02-13', 'Sherdog'))
        self.assertTrue(card['listing_only'])

    def test_made_men_missing_or_inconsistent_backup_is_a_failure(self):
        marker = Mock()
        for page in ['<p>Loading</p>', BACKUP.replace('has 1', 'has 2'), BACKUP.replace('Feb 13', 'Feb 14'),
                     BACKUP.replace('/events/', 'https://other.test/events/')]:
            with self.subTest(page=page), self.assertRaises(ValueError):
                made_men_schedule('oh', MADE_MEN, URLS[MADE_MEN], Mock(side_effect=[URLError('DNS'), page]),
                                  on_fallback=marker)
        marker.assert_not_called()

    def test_made_men_scan_marks_backup_and_preserves_the_listing_on_failure(self):
        key = 'oh: Made Men Promotions'
        ohio = BACKUP.replace('New Cumberland, West Virginia', 'Youngstown, Ohio')
        with TemporaryDirectory() as root:
            store = NationwideStore(Path(root) / 'events.db', sqlite=True)
            store.initialize()
            for payload, expected in [(ohio, ('fallback: Sherdog', 1)), (ohio, ('fallback: Sherdog', 1)),
                                      (URLError('DNS'), ('URLError', None))]:
                with patch('nationwide.fetch_html', side_effect=[URLError('DNS'), payload]):
                    scan(store, today=date(2027, 1, 1), only_source=key)
                with store.transaction() as db:
                    record = db('SELECT status,count FROM nationwide_scans WHERE source=?', (key,)).fetchone()
                self.assertEqual(record, expected)
                self.assertEqual(len(store.cards()), 1)

    def test_backup_edition_and_promoter_title_identify_same_venue_and_night_only(self):
        card = dict(name='Live MMA at Penguin City', source=MADE_MEN, state='oh', category='mma',
                    date='2026-12-12', venue='460 E Federal St, Youngstown, OH 44503')
        backup = dict(card, name='Live MMA at Penguin City 13', source='Sherdog',
                      venue='Penguin City Brewery, Youngstown, Ohio')
        self.assertTrue(already_listed(card, {'backup': ('mma', backup)}))
        self.assertTrue(already_listed(backup, {'primary': ('mma', card)}))
        for change in [dict(date='2026-12-13'), dict(venue='Other, Akron, Ohio'), dict(source='Other')]:
            self.assertFalse(already_listed(card, {'backup': ('mma', dict(backup, **change))}))
        self.assertFalse(already_listed(card, {'backup': ('boxing', backup)}))

    @patch('eastern_calendars.fetch_source')
    def test_legends_confirms_sport_date_and_state_avoids_registry_duplicates(self, detail):
        name = 'Legends Fight Series'
        row = '''<main><div class="wp-block-column">Professional Boxing Newark, OH
            <a href="/event-card/january-15-boxing/">View Details</a></div></main>'''
        fields = ('Friday Night Fights', 'Cherry Valley Event Center, Newark, OH', 'Friday January 15th, 2027')
        page = '<title>January 15 - Boxing - LFS</title>' + ''.join(
            f'<div class="is-acf-field"><div class="value">{field}</div></div>' for field in fields)
        detail.return_value = ('', page)
        card, = READERS[name]('oh', name, PROMOTERS[name], row + row.replace(', OH', ', KY'))
        self.assertEqual((card['date'], card['category']), ('2027-01-15', 'boxing'))
        self.assertTrue(already_listed(card, {'registry': ('boxing', dict(card, name=card['name'].upper()))}))
        detail.assert_called_once()
        for wrong in [page.replace('15th', '14th'), page.replace(', OH', ', WV'), page.replace('Boxing', 'MMA')]:
            detail.return_value = ('', wrong)
            with self.assertRaises(ValueError):
                list(READERS[name]('oh', name, PROMOTERS[name], row))

    @patch('eastern_calendars.fetch_source')
    def test_ego_checks_the_organizer_venue_date_and_sport(self, detail):
        name = 'Ego Combat'
        title = 'Ego Fight Series: No Love Lost'
        metadata = '''<span class="event-meta__date">Sat Feb 27 , 2027 6:00 PM</span>
            <span class="event-meta__location">The Piqua Center, 45356</span>'''
        row = f'''<div class="event__content__titles"><h3 class="event__title">
            <a href="/events/egocombat/2583540">{title}</a></h3>{metadata}</div>'''
        page = f'''<h1>{title}</h1><div class="hero__meta">{metadata}</div>
            All MMA bouts are sanctioned under The Ohio Athletic Commission'''
        detail.return_value = ('', page)
        card, = READERS[name]('oh', name, PROMOTERS[name], row)
        self.assertEqual((card['name'], card['date'], card['category']), (title, '2027-02-27', 'mma'))
        for wrong in [page.replace('Feb 27', 'Feb 28'), page.replace('MMA', 'Boxing')]:
            detail.return_value = ('', wrong)
            with self.assertRaises(ValueError):
                list(READERS[name]('oh', name, PROMOTERS[name], row))
        with self.assertRaises(ValueError):
            list(READERS[name]('oh', name, PROMOTERS[name], row.replace('egocombat', 'different')))


class LouisianaCalendarTests(TestCase):
    source = next(entry for entry in COMMISSION_TABLES if entry[0] == 'la')
    table = '''<h3>Upcoming Events</h3><table><tr><th>Date</th><th>Event&nbsp;Name</th>
        <th>Location</th><th>Year</th><th>Event Type</th></tr>
        <tr><td>January 2, 2027</td><td>Club Night</td><td>Scott</td><td>2027</td><td>Wrestling</td></tr></table>'''

    def test_wrestling_only_and_explicitly_empty_calendar_are_valid(self):
        archive = self.table.replace('Upcoming', 'Past').replace('Wrestling', 'MMA')
        for data in [self.table, '<div class="events-container"><p>No upcoming events scheduled.</p></div>']:
            self.assertEqual(list(commission_cards(*self.source, data + archive)), [])

    def test_partial_calendar_archive_and_wrong_year_are_not_empty_successes(self):
        for data in [self.table.replace('Upcoming', 'Past'), self.table.replace('<td>2027</td>', ''),
                     self.table.replace('<td>2027</td>', '<td>2026</td>')]:
            with self.assertRaises(ValueError):
                list(commission_cards(*self.source, data))

    def test_upcoming_table_with_optional_results_field_does_not_read_the_archive(self):
        page = self.table.replace('Wrestling', 'MMA').replace('</th></tr>', '</th><th>Results</th></tr>')
        page = page.replace('</td></tr>', '</td><td>N/A</td></tr>')
        card, = commission_cards(*self.source, page + page.replace('Upcoming', 'Past'))
        self.assertEqual((card['date'], card['category']), ('2027-01-02', 'mma'))

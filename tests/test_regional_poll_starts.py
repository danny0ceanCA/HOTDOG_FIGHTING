import json
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from flask import Flask

from amateur_events import card_page_rows, init_amateur_events, refresh_amateur_lineups, regional_event
from regional_desk_cards import LocalCards


class RegionalPollStartTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name, 'starts.db')
        init_amateur_events(self.db)
        self.slug = 'mma-local-promo'
        self.card = dict(name='Summer showcase', url='https://camomma.org/events/local-promo',
                         date='2026-07-11', venue='California', source='Official')

    def save_card(self, **updates):
        card = dict(self.card, **updates)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT OR REPLACE INTO amateur_event_cache VALUES (?,?)', ('mma', json.dumps([card])))
            conn.executemany('INSERT OR REPLACE INTO amateur_event_pages VALUES (?,?,?)', card_page_rows('mma', [card]))
        return card

    def import_schedule(self, clock):
        html = f'''<h1>Summer showcase</h1><div><p>When</p><p>Saturday, July 11, 2026</p>{clock}</div>
            <div><p>Weigh-in</p><p>Saturday, July 11, 2026</p><p>Starts 9:00 AM</p></div>'''
        with patch('amateur_events.fetch_html', return_value=html) as fetch:
            refresh_amateur_lineups(self.db)
            fetch.assert_called_once_with(self.card['url'])

    def start(self):
        return regional_event(self.db, self.slug)['starts_at']

    def test_event_start_is_cached_with_pacific_dst_and_no_weigh_in_substitution(self):
        self.save_card()
        self.import_schedule('<p>Starts <!-- -->6:30 PM</p>')
        with patch('amateur_events.fetch_html', side_effect=OSError) as fetch:
            refresh_amateur_lineups(self.db)
            self.assertEqual(self.start(), '2026-07-11T18:30:00-07:00')
            self.assertEqual(fetch.call_count, 1)
        self.import_schedule('')
        self.assertIsNone(self.start())

    def test_rescheduling_the_calendar_or_desk_drops_the_previous_days_start(self):
        self.save_card()
        self.import_schedule('<p>Starts 6:30 PM</p>')
        self.save_card(date='2026-07-12')
        self.assertIsNone(self.start())
        self.save_card()
        app = Flask(__name__)
        desk = LocalCards(self.db)
        app.extensions['local_regional_cards'] = desk
        with app.app_context():
            desk.save_details(self.slug, 'mma', dict(self.card, date='2026-07-12'), 0)
            self.assertIsNone(self.start())
            desk.save_details(self.slug, 'mma', dict(self.card, date='2026-07-12', starts_at='2026-07-12T14:00'), 1)
            self.assertEqual(self.start(), '2026-07-12T14:00:00-07:00')

    def test_structured_import_normalizes_utc_and_rejects_invalid_or_date_only_values(self):
        self.save_card(starts_at='2026-07-12T01:00:00Z')
        self.assertEqual(self.start(), '2026-07-11T18:00:00-07:00')
        for bad in (None, '', '2026-07-11', 'unknown', '2026-07-13T01:00:00Z'):
            with self.subTest(value=bad):
                self.save_card(starts_at=bad)
                self.assertIsNone(self.start())

    def test_inaugural_seed_uses_the_published_card_start(self):
        self.assertEqual(regional_event(self.db, 'battle-at-the-hive-5')['starts_at'], '2026-12-11T18:00:00-08:00')

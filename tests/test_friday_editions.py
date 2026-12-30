import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

from amateur_events import init_amateur_events
from friday_editions import read_weekend_edition, refresh_weekend_edition


class FridayEditionTests(unittest.TestCase):
    def setUp(self):
        self.db = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'test.db'
        init_amateur_events(self.db)
        self.enterContext(patch('friday_editions.settings', return_value=('test', 'test-model')))
        self.model = self.enterContext(patch('friday_editions.request_json', return_value={'pick': 1}))
        self.monday = date(2026, 12, 14)
        self.friday = '2026-12-18'
        self.mma = dict(date=self.friday, name='Winter MMA', venue='Arena · Commerce, CA',
                        url='https://camomma.org/events/winter-mma')
        self.boxing = dict(date='2026-12-17', end_date=self.friday, name='Golden Tournament',
                           venue='San Jose, CA', url='https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=77')

    def cache(self, sport, cards):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT OR REPLACE INTO amateur_event_cache VALUES(?,?)', (sport, json.dumps(cards)))

    def test_no_read_path_writes_and_guard_for_inaugural_or_missing_source(self):
        missing = self.db.with_name('missing.sqlite')
        self.assertIsNone(read_weekend_edition(missing))
        self.assertFalse(missing.exists())
        self.cache('mma', [self.mma])
        self.assertIsNone(refresh_weekend_edition(self.db, today=self.monday))
        self.cache('boxing', [self.boxing])
        self.assertIsNone(refresh_weekend_edition(self.db, today=date(2026, 12, 13)))
        self.assertIsNone(read_weekend_edition(self.db))
        self.model.assert_not_called()
        with closing(sqlite3.connect(self.db)) as db:
            self.assertFalse(db.execute("SELECT name FROM sqlite_master WHERE name='regional_friday_editions'").fetchone())

    def test_padded_copy_is_excluded_from_friday_leads_and_notes(self):
        filler = 'To see where the corners split, you had to read the gym names.'
        self.cache('mma', [dict(self.mma, details=filler)])
        self.cache('boxing', [])
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT INTO amateur_bout_lineups VALUES(?,?)', ('mma-winter-mma', json.dumps([
                dict(number=1, red='Red', blue='Blue', details=filler)])))
        issue = refresh_weekend_edition(self.db, today=self.monday)
        self.assertNotIn(filler, json.dumps(issue))
        self.assertEqual(issue['cards'][0]['title'], 'Winter MMA')
        self.assertIn('1 matchup', issue['cards'][0]['note'])

    def test_overlap_sources_persistence_and_one_call_per_change(self):
        self.cache('mma', [self.mma])
        self.cache('boxing', [self.boxing, dict(self.boxing, date='2026-12-22', end_date='2026-12-22')])
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT INTO amateur_bout_lineups VALUES(?,?)', ('mma-winter-mma', json.dumps([
                dict(number=1, red='Red', blue='Blue', details='135 lbs · Club Title')])))
        issue = refresh_weekend_edition(self.db, today=self.monday)
        self.assertEqual(issue['friday'], self.friday)
        self.assertIn('Red vs. Blue', issue['intro'])
        self.assertEqual([card['slug'] for card in issue['cards']], ['boxing-77', 'mma-winter-mma'])
        self.assertEqual(read_weekend_edition(self.db, friday=date.fromisoformat(self.friday)), issue)
        self.assertEqual(refresh_weekend_edition(self.db, today=date(2026, 12, 19)), issue)
        self.model.assert_called_once()
        self.cache('boxing', [])
        changed = refresh_weekend_edition(self.db, today=date(2026, 12, 20))
        self.assertEqual([c['slug'] for c in changed['cards']], ['mma-winter-mma'])
        self.assertEqual((changed['published_on'], changed['updated_on']), ('2026-12-14', '2026-12-20'))
        later = refresh_weekend_edition(self.db, today=date(2026, 12, 22))
        self.assertEqual(later['cards'], [])
        self.assertEqual(read_weekend_edition(self.db), later)
        self.assertEqual(read_weekend_edition(self.db, friday=self.friday), changed)

    def test_model_failure_or_invalid_selection_never_adds_details(self):
        self.cache('mma', [self.mma])
        self.cache('boxing', [self.boxing])
        self.model.side_effect = TimeoutError
        issue = refresh_weekend_edition(self.db, today=self.monday)
        self.assertEqual(issue['intro'], 'Golden Tournament is on the calendar for San Jose, CA.')
        self.assertEqual(refresh_weekend_edition(self.db, today=self.monday), issue)
        self.model.assert_called_once()
        self.model.side_effect = None
        self.model.return_value = {'pick': -1, 'quote': 'fabricated'}
        self.cache('boxing', [dict(self.boxing, venue='San Francisco, CA')])
        issue = refresh_weekend_edition(self.db, today=self.monday)
        self.assertEqual(issue['intro'], 'Golden Tournament is on the calendar for San Francisco, CA.')
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DELETE FROM amateur_event_cache WHERE sport='boxing'")
        self.assertEqual(refresh_weekend_edition(self.db, today=self.monday), issue)

    def test_updated_card_list_wins_if_model_reply_arrives_late(self):
        self.cache('mma', [self.mma])
        self.cache('boxing', [self.boxing])

        def update_while_selecting(*_):
            self.cache('mma', [])
            refresh_weekend_edition(self.db, today=self.monday)
            return {'pick': 1}

        self.model.side_effect = update_while_selecting
        issue = refresh_weekend_edition(self.db, today=self.monday)
        self.assertNotIn('Winter MMA', issue['intro'])
        self.assertEqual([c['slug'] for c in issue['cards']], ['boxing-77'])
        self.model.assert_called_once()

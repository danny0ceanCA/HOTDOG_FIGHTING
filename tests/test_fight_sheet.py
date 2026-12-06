from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from app import create_app
from fight_sheet import weekend_label


class FightSheetRoutes(TestCase):
    def setUp(self):
        db = Path(self.enterContext(TemporaryDirectory())) / 'public.db'
        self.client = create_app(db, discussion_database_url='').test_client()

    def test_first_issue_is_public_and_linked_from_both_sports(self):
        path = '/regional/friday/2026-12-11'
        for sport in ('mma', 'boxing'):
            landing = BeautifulSoup(self.client.get('/regional/' + sport).data, 'html.parser')
            response = self.client.get(landing.select_one('.fight-sheet-strip')['href'])
            self.assertEqual(response.location, path)
        page = BeautifulSoup(self.client.get(path).data, 'html.parser')
        self.assertEqual(len(page.select('.sheet-stop')), 5)
        self.assertEqual([day.h2.text for day in page.select('.sheet-day')], [
            'Friday, December 11', 'Saturday, December 12', 'Sunday, December 13'])
        self.assertEqual(page.select_one('[data-share-path]')['data-share-path'], path)
        for link in page.select('.sheet-links a'):
            if link['href'].startswith('/'):
                self.assertEqual(self.client.get(link['href']).status_code, 200)
        self.assertEqual(self.client.get('/regional/friday/2026-12-12').status_code, 404)
        self.assertEqual(self.client.get('/regional/friday/garbage').status_code, 404)
        self.assertEqual(self.client.get('/regional/friday/2027-01-01').status_code, 404)

    def test_removed_opponent_is_not_promoted_as_current(self):
        with patch('fight_sheet.cached_amateur_lineup', return_value=[]):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
        hive = page.select_one('[data-event-slug="battle-at-the-hive-5"]')
        self.assertIn('lineup has changed', hive.text)
        self.assertNotIn('Ryan Harwell', hive.text)
        self.assertEqual(weekend_label(date(2027, 12, 31).isoformat()), 'December 31, 2027–January 2, 2028')

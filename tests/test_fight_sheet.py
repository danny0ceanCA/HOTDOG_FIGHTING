from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import PACIFIC
from app import create_app
from fight_sheet import FIRST_EDITION, weekend_label
from regional_fixtures import hive_before_results
from regional_polls import matchup_for


class FightSheetRoutes(TestCase):
    def setUp(self):
        db = Path(self.enterContext(TemporaryDirectory())) / 'public.db'
        self.client = create_app(db, discussion_database_url='').test_client()

    def test_first_issue_is_public_without_state_page_shortcuts(self):
        path = '/regional/friday/2026-12-11'
        self.assertEqual(self.client.get('/regional/friday').location, path)
        for sport in ('mma', 'boxing'):
            landing = BeautifulSoup(self.client.get('/regional/' + sport).data, 'html.parser')
            self.assertIsNone(landing.select_one('a[href="/regional/friday"]'))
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
        with hive_before_results(), patch('fight_sheet.cached_amateur_lineup', return_value=[]):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
        hive = page.select_one('.sheet-stop[data-event-slug="battle-at-the-hive-5"]')
        self.assertIn('lineup has changed', hive.text)
        self.assertNotIn('Ryan Harwell', hive.text)
        self.assertEqual(weekend_label(date(2027, 12, 31).isoformat()), 'December 31, 2027–January 2, 2028')

    def test_empty_feed_after_results_does_not_invalidate_the_filed_pairings(self):
        # A stale calendar date cannot reopen picks after a result was published.
        clock = self.enterContext(patch('regional_poll_routes.datetime', wraps=datetime))
        clock.now.return_value = datetime(2026, 12, 6, tzinfo=PACIFIC)
        with patch('fight_sheet.cached_amateur_lineup', return_value=[]):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
        card = page.select_one('.sheet-stop[data-event-slug="battle-at-the-hive-5"]')
        self.assertIn('Jayden Allanach and Ryan Harwell', card.text)
        self.assertNotIn('lineup has changed', card.text)
        poll = page.select_one('.sheet-poll-link')['href']
        self.assertEqual(self.client.get(poll).status_code, 200)
        self.assertIsNone(page.select_one('.sheet-poll form'))
        self.assertEqual(self.client.post(poll).status_code, 409)

    def test_featured_title_bout_accepts_picks_on_the_sheet_and_shares_the_same_ballot(self):
        self.enterContext(hive_before_results())
        clock = self.enterContext(patch('regional_poll_routes.datetime', wraps=datetime))
        clock.now.return_value = datetime(2026, 12, 6, tzinfo=PACIFIC)
        sheet = '/regional/friday/2026-12-11'
        origin = 'https://hotdogfighting.com'
        event = '/regional/events/battle-at-the-hive-5'
        poll = event + '/picks/' + matchup_for('John Parreira', 'Daniel Stonefield').key
        page = BeautifulSoup(self.client.get(sheet, base_url=origin).data, 'html.parser')
        [feature] = page.select('.sheet-poll')
        self.assertIsNotNone(feature.find(id='featured-poll-heading'))
        self.assertEqual(feature.select_one('.sheet-poll-link')['href'], poll)
        self.assertEqual(feature.select_one('[data-share-path]')['data-share-path'], poll)
        [form] = feature.select('.bout-poll form')
        self.assertEqual(form['action'], poll)
        choices = form.select('button[name=choice]')
        self.assertEqual([button.get_text(strip=True) for button in choices], ['John Parreira', 'Daniel Stonefield'])
        data = {item['name']: item['value'] for item in form.select('input[name]')}
        response = self.client.post(form['action'], base_url=origin, data={**data, 'choice': choices[1]['value']},
                                    headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 200)
        updated = BeautifulSoup(response.get_json()['html'], 'html.parser')
        share = feature.select_one('[data-share-path] a')['href']
        standalone = BeautifulSoup(self.client.get(share).data, 'html.parser')
        revisited = BeautifulSoup(self.client.get(sheet, base_url=origin).data, 'html.parser').select_one('.sheet-poll')
        for ballot in (updated, standalone, revisited):
            self.assertEqual(ballot.select_one('.pick-count').get_text(strip=True), '1 pick')
            self.assertEqual(ballot.select_one('[aria-pressed=true] .pick-name').text, 'Daniel Stonefield')
            self.assertIsNotNone(ballot.find('a', href=event + '#discussion'))

    def test_feature_uses_live_pairings_and_skips_placeholders(self):
        bouts = [dict(number=1, red='Ari Hill', blue='TBD', details='Title'),
                 dict(number=2, red='Chris Lee', blue='Sam Cruz', details='')]
        clock = self.enterContext(patch('regional_poll_routes.datetime', wraps=datetime))
        clock.now.return_value = datetime(2026, 12, 15, tzinfo=PACIFIC)
        with hive_before_results(), patch('fight_sheet.cached_amateur_lineup', return_value=bouts):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
        feature = page.select_one('.sheet-poll')
        self.assertEqual([name.text for name in feature.select('.pick-name')], ['Chris Lee', 'Sam Cruz'])
        self.assertIn('Final', feature.select_one('.pick-count').text)
        self.assertIsNone(feature.select_one('.bout-poll form'))
        self.assertNotIn('Daniel Stonefield', feature.text)
        self.assertNotIn('TBD', feature.text)

    def test_open_boxing_poll_takes_priority_over_a_closed_mma_title_bout(self):
        self.enterContext(hive_before_results())

        def lineup(db, slug):
            if slug == 'boxing-692278':
                return [dict(number=1, red='Jo Ray', blue='Taylor Brook', details='')]
            return None

        with patch('fight_sheet.cached_amateur_lineup', side_effect=lineup), \
             patch('fight_sheet.voting_is_open', side_effect=lambda event: event['category'] == 'boxing'):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
        [feature] = page.select('.sheet-poll')
        self.assertIn('Jo Ray', feature.text)
        self.assertIn('boxing-692278', feature.select_one('.sheet-poll-link')['href'])

    def test_changed_or_unavailable_issue_cards_cannot_supply_a_poll(self):
        filed = FIRST_EDITION['cards'][0]
        issue = dict(FIRST_EDITION, friday='2027-01-01', cards=[dict(filed, date='2027-01-01')])
        with patch('fight_sheet.read_weekend_edition', return_value=issue):
            page = BeautifulSoup(self.client.get('/regional/friday/2027-01-01').data, 'html.parser')
            self.assertIsNone(page.select_one('.sheet-poll'))
        with hive_before_results(), patch('fight_sheet.cached_amateur_lineup', return_value=[]):
            page = BeautifulSoup(self.client.get('/regional/friday/2026-12-11').data, 'html.parser')
            self.assertIsNone(page.select_one('.sheet-poll'))

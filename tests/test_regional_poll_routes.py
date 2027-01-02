import json
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import PACIFIC
from app import create_app
from regional_fixtures import hive_before_results
from regional_poll_routes import voting_is_open


class RegionalPollRouteTests(unittest.TestCase):
    event = '/regional/events/battle-at-the-hive-5'

    def setUp(self):
        self.enterContext(hive_before_results())
        directory = self.enterContext(TemporaryDirectory())
        self.db = Path(directory) / 'news.db'
        self.app = create_app(self.db, discussion_database_url='')
        self.client = self.app.test_client()
        self.clock = self.enterContext(patch('regional_poll_routes.datetime', wraps=datetime))
        self.clock.now.return_value = datetime(2026, 12, 6, 12, tzinfo=PACIFIC)

    def page(self, path, client=None):
        response = (client or self.client).get(path)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser')

    def test_event_vote_then_change_from_shared_page_and_legacy_event(self):
        card = self.page(self.event)
        self.assertEqual(len(card.select('form[action*="/picks/"]')), 10)
        form = card.select_one('.bout-poll form')
        path = form['action']
        red, blue = form.select('button[name=choice]')
        self.assertIn(path, card.select_one('.bout-poll [data-share-path] a')['href'])
        vote = dict(choice=red['value'], csrf=form.select_one('[name=csrf]')['value'], view='event')
        result = self.client.post(path, data=vote)
        self.assertEqual(result.status_code, 303)
        self.assertEqual(result.location, self.event + '#poll-' + path.rsplit('/', 1)[-1])
        self.client.post(path, data=vote)
        share = self.page(path)
        self.assertIn('1 pick', share.select_one('.pick-count').text)
        self.assertEqual(share.select_one('[aria-pressed=true]')['value'], red['value'])
        self.assertTrue(share.select_one('a[href$="#discussion"]'))
        visitor = self.app.test_client()
        second = self.page(path, visitor)
        self.assertFalse(second.select('.pick-result'))
        self.assertEqual(visitor.post(path, data=vote).status_code, 400)
        second_form = second.select_one('.bout-poll form')
        self.assertEqual(visitor.post(path, data=dict(choice=blue['value'],
                         csrf=second_form.select_one('[name=csrf]')['value'])).status_code, 303)
        self.assertEqual([s.text.strip() for s in self.page(path).select('.pick-result')], ['50% (1)', '50% (1)'])
        legacy = self.page(self.event.replace('/regional/', '/amateur/'))
        self.assertEqual(legacy.select_one('.bout-poll button[name=choice][aria-pressed=true]')['value'], red['value'])
        vote.update(choice=blue['value'], view='poll')
        changed = self.client.post(path, data=vote)
        self.assertEqual(changed.location, path)
        self.assertEqual([s.text.strip() for s in self.page(path).select('.pick-result')], ['0% (0)', '100% (2)'])
        self.assertIn('no-store', changed.headers['Cache-Control'])

    def test_inline_vote_and_change_return_only_the_matching_ballot_for_each_view(self):
        event_forms = self.page(self.event).select('.bout-poll form')
        shared_form = self.page(event_forms[1]['action']).select_one('.bout-poll form')
        for form, view in [(event_forms[0], 'event'), (shared_form, 'poll')]:
            path = form['action']
            ballot_id = form.find_parent(class_='bout-poll')['id']
            red, blue = [button['value'] for button in form.select('[name=choice]')]
            with self.subTest(view=view):
                for choice, split in [(red, ['100% (1)', '0% (0)']), (blue, ['0% (0)', '100% (1)'])]:
                    data = {item['name']: item['value'] for item in form.select('input[name]')}
                    self.assertEqual(data['view'], view)
                    self.assertTrue(data['csrf'])
                    response = self.client.post(path, data={**data, 'choice': choice},
                                                headers={'Accept': 'application/json'})
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response.is_json)
                    self.assertNotIn('Location', response.headers)
                    self.assertIn('no-store', response.headers['Cache-Control'])
                    result = response.get_json()
                    self.assertIsInstance(result['message'], str)
                    fragment = BeautifulSoup(result['html'], 'html.parser')
                    self.assertIsNone(fragment.find('main'))
                    ballots = fragment.select('.bout-poll')
                    self.assertEqual([ballot['id'] for ballot in ballots], [ballot_id])
                    self.assertEqual(fragment.select_one('.pick-count').get_text(strip=True), '1 pick')
                    self.assertEqual(fragment.select_one('[aria-pressed=true]')['value'], choice)
                    self.assertEqual([s.get_text(' ', strip=True) for s in fragment.select('.pick-result')], split)
                    form = fragment.select_one('.bout-poll form')
                    self.assertEqual(form['action'], path)
                    board = '#discussion' if view == 'event' else self.event + '#discussion'
                    self.assertIsNotNone(fragment.find('a', href=board))

    def test_inline_submission_errors_keep_their_status_and_explain_the_outcome(self):
        form = self.page(self.event).select_one('.bout-poll form')
        path = form['action']
        data = dict(choice=form.button['value'], csrf=form.select_one('[name=csrf]')['value'], view='event')
        headers = {'Accept': 'application/json'}
        invalid = self.client.post(path, data={**data, 'csrf': ''}, headers=headers)
        self.clock.now.return_value = datetime(2026, 12, 12, tzinfo=PACIFIC)
        closed = self.client.post(path, data=data, headers=headers)
        with patch('regional_poll_routes.cached_amateur_lineup', return_value=[]):
            removed = self.client.post(path, data=data, headers=headers)
        for response, status in [(invalid, 400), (closed, 409), (removed, 404)]:
            with self.subTest(status=status):
                self.assertEqual(response.status_code, status)
                self.assertTrue(response.is_json)
                self.assertTrue(response.get_json()['message'].strip())
        self.assertIn('0 picks', self.page(path).select_one('.pick-count').get_text(strip=True))

    def test_replaced_fighter_expires_shared_page_and_form(self):
        form = self.page(self.event).select_one('.bout-poll form')
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT INTO amateur_bout_lineups VALUES (?, ?)', ('battle-at-the-hive-5', json.dumps([
                dict(number=1, red='Jayden Allanach', blue='New Fighter', details='135 lb'),
                dict(number=2, red='Other Fighter', blue='TBD', details=''),
            ])))
        path = form['action']
        removed = self.client.get(path)
        self.assertEqual(removed.status_code, 404)
        self.assertIn(self.event + '#bout-card-heading', removed.get_data(as_text=True))
        self.assertEqual(self.client.post(path, data={'choice': form.button['value'],
                         'csrf': form.select_one('[name=csrf]')['value']}).status_code, 404)
        polls = self.page(self.event).select('.bout-poll form')
        self.assertEqual(len(polls), 1)
        self.assertNotEqual(polls[0]['action'], path)

    def test_closing_invalid_choices_and_unavailable_storage(self):
        form = self.page(self.event).select_one('.bout-poll form')
        path = form['action']
        vote = dict(choice='nobody', csrf=form.select_one('[name=csrf]')['value'])
        self.assertEqual(self.client.post(path, data=vote).status_code, 422)
        vote['choice'] = form.button['value']
        store = self.app.extensions['regional_polls']
        with patch.object(store, 'vote', side_effect=sqlite3.OperationalError()):
            self.assertEqual(self.client.post(path, data=vote).status_code, 503)
        with patch.object(store, 'tallies', side_effect=sqlite3.OperationalError()):
            self.assertFalse(self.page(self.event).select('.bout-poll form'))
        self.assertEqual(self.client.post(path, data=vote).status_code, 303)
        self.clock.now.return_value = datetime(2026, 12, 12, tzinfo=PACIFIC)
        self.assertEqual(self.client.post(path, data=vote).status_code, 409)
        locked = self.page(path, self.app.test_client())
        self.assertFalse(locked.select('.bout-poll form'))
        self.assertIn('100% (1)', locked.get_text(' ', strip=True))

    def test_poll_link_in_local_preview_stays_with_local_votes(self):
        self.app.config['INTERVIEW_PREVIEW'] = True
        form = self.page(self.event).select_one('.bout-poll form')
        page = self.page(form['action'])
        self.assertEqual(page.select_one('link[rel=canonical]')['href'], 'http://localhost' + form['action'])

    def test_exact_cutoff_and_date_only_cards_in_pacific_time(self):
        timed = {'date': '2026-12-11', 'starts_at': '2026-12-12T02:00:00+00:00'}
        untimed = {'date': '2026-12-11', 'end_date': '2026-12-13'}
        self.clock.now.return_value = datetime(2026, 12, 10, 23, 59, tzinfo=PACIFIC)
        self.assertTrue(voting_is_open(untimed))
        self.clock.now.return_value = datetime(2026, 12, 11, 0, 0, tzinfo=PACIFIC)
        self.assertFalse(voting_is_open(untimed))
        self.clock.now.return_value = datetime(2026, 12, 11, 17, 59, tzinfo=PACIFIC)
        self.assertTrue(voting_is_open(timed))
        self.clock.now.return_value = datetime(2026, 12, 11, 18, 0, tzinfo=PACIFIC)
        self.assertFalse(voting_is_open(timed))

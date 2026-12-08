from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from threading import Event
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from interview_preview import create_preview_app, interview_article_key
from interview_storage import Interview, InterviewStore


class RegionalDeskControlsTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    root = '/interview-desk/battle-at-the-hive-5'
    pair = ('Jayden Allanach', 'Ryan Harwell')

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('test-fixture', '')):
            self.app = create_preview_app(Path(folder) / 'news.db', database_url='')
        self.owner = self.app.test_client()
        self.reader = self.app.test_client()
        with self.owner.session_transaction() as session:
            session.update(csrf='owner-token', interview_owner=int(time()) + 3600)

    def post(self, path, **fields):
        return self.owner.post(path, data={'csrf': 'owner-token', **fields})

    def test_settings_control_reservations_and_real_voice_entry(self):
        path = self.root + '/operations'
        self.assertEqual(self.reader.get(path).status_code, 403)
        self.assertEqual(self.owner.post(path, data={'action':'limits'}).status_code, 400)
        self.assertEqual(self.post(path, action='limits', slots=7, minutes=9).status_code, 422)
        self.assertEqual(self.post(path, action='limits', slots=1, minutes=2, paused='yes').status_code, 303)
        self.post(self.root + '/invites', fighters=['0','1'])
        with self.store.card(self.slug) as interviews:
            self.assertEqual(interviews, {})
        self.post(self.root + '/invites', fighters='0')
        with self.store.card(self.slug, write=True) as interviews:
            invite = interviews[self.pair]
            invite.status = 'In progress'
        with self.reader.session_transaction() as session:
            session.update(csrf='fighter-token', fighter_interview=[self.slug,*self.pair,invite.nonce])
        data = dict(sdp='v=0', csrf='fighter-token')
        with patch('interview_preview.create_voice_session', return_value=('test-session','answer')) as provider, \
                patch('interview_preview.Timer') as timer:
            self.assertEqual(self.reader.post('/interview/voice-session', data=data).status_code, 409)
            provider.assert_not_called()
            self.post(path, action='limits', slots=1, minutes=2)
            response = self.reader.post('/interview/voice-session', data=data)
            self.assertEqual(response.status_code, 200)
            self.assertGreater(response.json['seconds_remaining'], 119)
            self.assertLessEqual(response.json['seconds_remaining'], 120)
            self.assertEqual(provider.call_args.args[-1]['voice_minutes'], 2)
            timer.return_value.start.assert_called_once()

    def test_published_interview_can_return_to_drafts_without_losing_link_or_comments(self):
        original_date = '2026-12-03T18:00:00+00:00'
        item = Interview(*self.pair, status='Published', title='Before the bout', body='Old body.',
                         transcript=[['Fighter','Private quote']], published_at=original_date)
        with self.store.card(self.slug, write=True) as interviews:
            interviews[self.pair] = item
        key = interview_article_key(item)
        edit = self.root + '/interviews/' + key + '/edit'
        link = '/regional/events/' + self.slug + '/interviews/' + key
        self.assertEqual(self.reader.get(edit).status_code, 403)
        def revision():
            page = BeautifulSoup(self.owner.get(edit).data, 'html.parser')
            return page.select_one('[name=revision]')['value']
        public = self.reader.get(link)
        self.assertEqual(public.status_code, 200)
        card_path = '/regional/events/' + self.slug
        self.assertIn(('http://localhost' + card_path).encode(), self.reader.get(card_path).data)
        form = BeautifulSoup(public.data, 'html.parser').select_one('#discussion form')
        self.reader.post(form['action'], data=dict(csrf=form.select_one('[name=csrf]')['value'],
                                                   display_name='Fan', body='Good luck.'))
        old = revision()
        args = dict(title='Changed headline', body='Edited copy.')
        self.assertEqual(self.post(edit, action='save', revision=old, **args).status_code, 302)
        self.assertEqual(self.post(edit, action='withdraw', revision=old, **args).status_code, 409)
        self.assertIn(b'Changed headline', self.reader.get(link).data)
        self.assertEqual(self.post(edit, action='withdraw', revision=revision(), **args).status_code, 302)
        self.assertEqual(self.reader.get(link).status_code, 404)
        self.assertIn(('https://hotdogfighting.com' + card_path).encode(), self.reader.get(card_path).data)
        self.assertNotIn(b'Changed headline', self.reader.get('/regional/mma').data)
        self.assertEqual(self.post(edit, action='publish', revision=revision(), **args).location, link)
        page = self.reader.get(link)
        self.assertIn(b'Good luck.', page.data)
        self.assertNotIn(b'Private quote', page.data)
        with self.store.card(self.slug) as interviews:
            self.assertEqual(interviews[self.pair].published_at, original_date)

    def test_moderation_can_be_scoped_to_a_card(self):
        boards = self.app.extensions['regional_discussions']
        boards.submit(self.slug, 'Fan', 'Hive comment', 'one', 'one')
        boards.submit('boxing-692278', 'Fan', 'Boxing comment', 'two', 'two')
        scoped = self.owner.get('/interview-desk/comments?event=' + self.slug)
        self.assertIn(b'Hive comment', scoped.data)
        self.assertNotIn(b'Boxing comment', scoped.data)
        self.assertIn(b'Boxing comment', self.owner.get('/interview-desk/comments').data)

    def test_owner_can_release_an_unstarted_interview_or_end_a_connected_call(self):
        path = self.root + '/voice-control'
        item = Interview(*self.pair, status='In progress')
        with self.store.card(self.slug, write=True) as entries:
            entries[self.pair] = item
        args = dict(fighter=item.fighter, opponent=item.opponent, version=sha256(item.nonce.encode()).hexdigest())
        with self.reader.session_transaction() as sess:
            sess.update(csrf='fighter-token', fighter_interview=[self.slug, *self.pair, item.nonce])
        self.assertEqual(self.reader.post(path, data={**args, 'csrf':'fighter-token', 'action':'release'}).status_code, 403)
        self.assertEqual(self.post(path, action='release', **args).status_code, 302)
        self.assertEqual(self.reader.get('/interview').status_code, 410)
        self.assertEqual(self.post(path, action='release', **args).status_code, 409)
        with self.store.card(self.slug, write=True) as entries:
            item = Interview(*self.pair, status='In progress', voice_start_requested=True, voice_session_id='fixture')
            entries[self.pair] = item
        args['version'] = sha256(item.nonce.encode()).hexdigest()
        self.assertEqual(self.post(path, action='release', **args).status_code, 409)
        with patch('interview_preview.hang_up', return_value=True) as end_call:
            self.assertEqual(self.post(path, action='hangup', **args).status_code, 302)
            end_call.assert_called_once_with('test-fixture', 'fixture')
        with self.store.card(self.slug) as entries:
            self.assertFalse(entries[self.pair].expired)

    def test_refresh_runs_once_and_reports_partial_source_failure(self):
        path = self.root + '/operations'
        started, release, lineups = Event(), Event(), Event()
        def calendars(_db):
            started.set()
            release.wait(4)
            return {'mma': 5, 'boxing': None}
        with patch('regional_operations.refresh_amateur_events', side_effect=calendars) as fetch, \
                patch('regional_operations.refresh_amateur_lineups'), \
                patch('regional_operations.refresh_nevada_events', return_value={}), \
                patch('regional_operations.refresh_regional_boxing',
                      side_effect=lambda _db: lineups.set() or {'tx-usab': 4}):
            try:
                self.assertEqual(self.post(path, action='refresh').status_code, 303)
                self.assertTrue(started.wait(2))
                self.assertEqual(self.post(path, action='refresh').status_code, 303)
                self.assertIn(b'Check refresh status', self.owner.get(path).data)
                fetch.assert_called_once()
            finally:
                release.set()
            self.assertTrue(lineups.wait(2))
            # The refresh publishes its final status after the state sources finish.
            for _ in range(10):
                response = self.owner.get(path)
                if b'Last desk refresh' in response.data:
                    break
            self.assertIn(b'5 listings saved', response.data)
            self.assertIn(b'Texas USA Boxing', response.data)
            self.assertIn(b'4 listings saved', response.data)
            self.assertIn(b'Source unavailable, cached calendar kept', response.data)

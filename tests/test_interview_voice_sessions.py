from io import BytesIO
import json
from pathlib import Path
from socket import gaierror
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from interview_preview import create_preview_app
from interview_storage import InterviewStore


class VoiceSessionTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    connect = '/interview/voice-session'

    def setUp(self):
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('test', '')):
            self.app = create_preview_app(Path(self.enterContext(TemporaryDirectory())) / 'news.db', database_url='')
        self.guest = self.app.test_client()
        owner = self.app.test_client()
        with owner.session_transaction() as session:
            session.update(csrf='owner', interview_owner=int(time()) + 60)
        response = owner.post(f'/interview-desk/{self.slug}/invites', data={'csrf':'owner', 'fighters':['0', '1']},
                              follow_redirects=True)
        page = BeautifulSoup(response.data, 'html.parser')
        self.invites = [urlsplit(link['href']).path for link in page.find_all('a', string='Open fighter view')]
        self.assertEqual(len(self.invites), 2)

    def accept(self, index):
        path = self.invites[index]
        consent = BeautifulSoup(self.guest.get(path).data, 'html.parser').select_one('[name=csrf]')['value']
        page = self.guest.post(path, data={'csrf':consent, 'consent':'yes'}, follow_redirects=True)
        self.assertEqual(page.status_code, 200)
        return BeautifulSoup(page.data, 'html.parser').select_one('#voice-submission [name=csrf]')['value']

    def test_definitively_rejected_setup_can_retry_but_ambiguous_timeout_cannot_create_a_duplicate_call(self):
        token = self.accept(0)
        data = dict(csrf=token, sdp='v=0')
        refused = HTTPError('https://example.org', 401, 'refused', {}, BytesIO(b'{}'))
        failures = [refused, URLError(gaierror()), ConnectionRefusedError(), TimeoutError()]
        with patch('interview_preview.create_voice_session', side_effect=failures) as create, self.assertLogs(
                self.app.logger, 'WARNING'):
            for _ in failures:
                self.assertEqual(self.guest.post(self.connect, data=data).status_code, 502)
            self.assertEqual(self.guest.post(self.connect, data=data).status_code, 409)
            self.assertEqual(create.call_count, 4)

    def test_two_tabs_in_one_browser_start_and_submit_their_own_interviews(self):
        first, second = self.accept(0), self.accept(1)
        self.assertNotEqual(first, second)
        origin = self.app.test_client()
        with origin.session_transaction() as other_session:
            other_session['csrf'] = 'another-browser'
        self.assertEqual(origin.post(self.connect, data=dict(csrf=first, sdp='v=0')).status_code, 400)
        with self.guest.session_transaction() as guest_session:
            old_token = guest_session['csrf']
        self.assertEqual(self.guest.post(self.connect, data=dict(csrf=old_token, sdp='v=0')).status_code, 409)
        with patch('interview_preview.create_voice_session', side_effect=[('a', 'offer'), ('b', 'offer')]) as create, patch(
                'interview_preview.Timer'):
            for token in (first, second):
                self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 200)
            people = [call.args[2] for call in create.call_args_list]
            self.assertNotEqual(*people)
        for token, person in zip((first, second), people):
            transcript = [['Fighter', f'I am {person}.']]
            outcome = self.guest.post('/interview', data=dict(csrf=token, transcript=json.dumps(transcript)))
            self.assertEqual(outcome.location, '/interview/thanks')
            with self.store.card(self.slug) as entries:
                self.assertEqual(next(row for row in entries.values() if row.fighter == person).transcript, transcript)
            self.assertEqual(self.guest.post('/interview', data=dict(csrf=token, transcript=json.dumps(transcript))).status_code, 410)

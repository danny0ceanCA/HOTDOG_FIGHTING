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
from regional_fixtures import hive_before_results


class VoiceSessionTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    connect = '/interview/voice-session'

    def setUp(self):
        self.enterContext(hive_before_results())
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('test', '')):
            self.app = create_preview_app(Path(self.enterContext(TemporaryDirectory())) / 'news.db', database_url='')
        self.guest = self.app.test_client()
        self.owner = self.app.test_client()
        with self.owner.session_transaction() as session:
            session.update(csrf='owner', interview_owner=int(time()) + 60)
        response = self.owner.post(f'/interview-desk/{self.slug}/invites', data={'csrf':'owner', 'fighters':['0', '1']},
                                   follow_redirects=True)
        page = BeautifulSoup(response.data, 'html.parser')
        self.invites = [urlsplit(link['href']).path for link in page.find_all('a', string='Open fighter view')]
        self.assertEqual(len(self.invites), 2)

    def accept(self, index):
        return self.accept_path(self.invites[index])

    def accept_path(self, path):
        consent = BeautifulSoup(self.guest.get(path).data, 'html.parser').select_one('[name=csrf]')['value']
        page = self.guest.post(path, data={'csrf':consent, 'consent':'yes'}, follow_redirects=True)
        self.assertEqual(page.status_code, 200)
        return BeautifulSoup(page.data, 'html.parser').select_one('#voice-submission [name=csrf]')['value']

    def test_cutoff_survives_restart_and_retries_a_failed_hangup(self):
        token = self.accept(0)
        start = time()
        with patch('interview_preview.time', return_value=start), patch('interview_preview.Timer') as timer, patch(
                'interview_preview.create_voice_session', return_value=('live-budget-test', 'answer')):
            voice = self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0'))
        self.assertEqual(voice.status_code, 200)
        # The original server's daemon timer never ran. The new process sees only shared interview storage.
        with patch('interview_preview.settings', return_value=('test', '')):
            other_app = create_preview_app(self.app.config['DB_FILE'], database_url='')
        sweep = other_app.extensions.get('end_overdue_voice_sessions')
        self.assertIsNotNone(sweep, 'a replacement server must enforce previously scheduled cutoffs')
        clock = self.enterContext(patch('interview_preview.time', return_value=start + 298))
        end = self.enterContext(patch('interview_preview.hang_up', side_effect=[False, True]))
        sweep()
        end.assert_not_called()
        clock.return_value = start + 301
        sweep()
        end.assert_called_once_with('test', 'live-budget-test')
        # A delayed timer and another tick cannot immediately repeat the failed provider request.
        callback = timer.call_args.args[1]
        callback(*timer.call_args.kwargs['args'])
        sweep()
        self.assertEqual(end.call_count, 1)
        clock.return_value += 60
        sweep()
        sweep()
        self.assertEqual(end.call_count, 2)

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
            retry = self.guest.post('/interview', data=dict(csrf=token, transcript=json.dumps(transcript)))
            self.assertEqual(retry.location, '/interview/thanks')

    def test_lost_submission_receipt_can_be_retried_without_rewriting_a_published_interview(self):
        token = self.accept(0)
        with patch('interview_preview.create_voice_session', return_value=('a', 'offer')), patch('interview_preview.Timer'):
            self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 200)
        reload_page = BeautifulSoup(self.guest.get('/interview').data, 'html.parser')
        receipt_key = reload_page.select_one('#voice-submission')['data-receipt-key']
        self.assertIsNone(reload_page.select_one('#start-voice'))
        original = dict(csrf=token, transcript=json.dumps([['Fighter', 'I train at the local gym.']]))
        self.assertEqual(self.guest.post('/interview', data=original).location, '/interview/thanks')
        with self.store.card(self.slug, write=True) as entries:
            item = next(row for row in entries.values() if row.voice_session_id == 'a')
            item.status, item.article_state = 'Published', 'published'
            item.body = 'Edited feature.'
            item.published_at = '2026-12-04T00:00:00+00:00'
        self.assertEqual(self.guest.get('/interview').location, '/interview/thanks')
        self.assertEqual(self.guest.post('/interview', data=original).location, '/interview/thanks')
        receipt = BeautifulSoup(self.guest.get('/interview/thanks').data, 'html.parser')
        self.assertEqual(receipt.select_one('#interview-receipt')['data-receipt-key'], receipt_key)
        changed = dict(csrf=token, transcript=json.dumps([['Fighter', 'Changed answer.']]))
        self.assertEqual(self.guest.post('/interview', data=changed).status_code, 409)
        self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 410)
        with self.store.card(self.slug) as entries:
            self.assertEqual(entries[item.fighter, item.opponent], item)

    def test_guest_can_recover_private_answers_without_finalizing_an_interrupted_call(self):
        token = self.accept(0)
        first = [['Fighter', 'I train at night.']]
        latest = [*first, ['Interviewer', 'After work?'], ['Fighter', 'Every Tuesday.']]
        def snapshot(turns, seq):
            return dict(csrf=token, transcript=json.dumps(turns), sequence=str(seq))

        url = '/interview/checkpoint'
        self.assertEqual(self.guest.post(url, data=snapshot(first, 2)).status_code, 409)
        with patch('interview_preview.create_voice_session', return_value=('practice', 'answer')), patch('interview_preview.Timer'):
            self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 200)
        self.assertEqual(self.guest.post(url, data=snapshot(first, 2)).status_code, 204)
        self.assertEqual(self.guest.post(url, data=snapshot(latest, 6)).status_code, 204)
        self.assertEqual(self.guest.post(url, data=snapshot(first, 2)).status_code, 204)
        self.assertEqual(self.guest.post(url, data=snapshot(latest, 6)).status_code, 204)
        for seq in (6, 7):
            self.assertEqual(self.guest.post(url, data=snapshot(first, seq)).status_code, 409)
        altered = [*latest[:-1], ['Fighter', 'EveryTuesday.']]
        self.assertEqual(self.guest.post(url, data=snapshot(altered, 7)).status_code, 409)
        for seq in (None, 2, 6, 7):
            data = snapshot(first, seq)
            if seq is None:
                del data['sequence']
            self.assertEqual(self.guest.post('/interview', data=data).status_code, 409)
        recovered = self.guest.get('/interview')
        self.assertIn('no-store', recovered.headers['Cache-Control'])
        checkpoint = BeautifulSoup(recovered.data, 'html.parser').select_one('#voice-checkpoint')
        self.assertEqual(json.loads(checkpoint.string), dict(sequence=6, transcript=latest))
        self.assertEqual(self.store.publications(), [])
        with self.store.card(self.slug) as entries:
            item = next(row for row in entries.values() if row.voice_session_id == 'practice')
            self.assertEqual((item.status, item.body, item.drafted_at, item.article_state), ('In progress', '', None, ''))
        # A second invite in the same browser must never inherit the first guest's partial answers.
        self.accept(1)
        self.assertNotIn(b'Every Tuesday.', self.guest.get('/interview').data)
        self.assertEqual(self.app.test_client().get(self.invites[0]).status_code, 410)
        self.assertEqual(self.guest.get(self.invites[0]).location, '/interview')
        self.assertIn(b'Every Tuesday.', self.guest.get('/interview').data)
        self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 409)
        self.assertEqual(self.guest.post('/interview', data=snapshot(latest, 6)).location, '/interview/thanks')
        self.assertEqual(self.guest.post(url, data=snapshot(latest, 6)).status_code, 410)
        self.assertEqual(self.guest.post('/interview', data=snapshot(latest, 6)).location, '/interview/thanks')

    def test_original_invite_recovers_only_its_guests_saved_call_after_a_bout_substitution(self):
        desk = '/interview-desk?event=' + self.slug
        page = BeautifulSoup(self.owner.get(desk).data, 'html.parser')
        form = page.select_one('#fighter-0 .dr-coach-form form')
        fields = {el['name']: el['value'] for el in form.select('input[type=hidden]')}
        self.owner.post(form['action'], data=dict(fields, name='Taylor East'))
        page = BeautifulSoup(self.owner.get(desk).data, 'html.parser')
        coach_path = urlsplit(page.find('a', string='Open coach view')['href']).path
        guests = [('Fighter', self.invites[0]), ('Coach', coach_path)]
        with patch('interview_preview.create_voice_session', side_effect=[('a', 'answer'), ('b', 'answer')]) as provider, \
                patch('interview_preview.Timer'):
            for role, path in guests:
                token = self.accept_path(path)
                self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 200)
                turns = [[role, f'My saved {role.lower()} answer.']]
                result = self.guest.post('/interview/checkpoint',
                                         data=dict(csrf=token, sequence=1, transcript=json.dumps(turns)))
                self.assertEqual(result.status_code, 204)
            changed = self.owner.post(f'/interview-desk/{self.slug}/lineup', data=dict(
                csrf='owner', revision=0, action='save', lineup='Jayden Allanach | Replacement'))
            self.assertEqual(changed.status_code, 303)
            # The other corner never consented. Its original link cannot start an interview.
            self.assertEqual(self.guest.get(self.invites[1]).status_code, 404)
            for role, path in guests:
                with self.subTest(role=role):
                    self.assertIn(self.app.test_client().get(path).status_code, (404, 410))
                    restored = self.guest.get(path, follow_redirects=True)
                    self.assertEqual(restored.status_code, 200)
                    page = BeautifulSoup(restored.data, 'html.parser')
                    self.assertIn('The card has changed since your call', page.get_text())
                    self.assertIn('Jayden Allanach vs. Ryan Harwell', page.get_text())
                    turns = [[role, f'My saved {role.lower()} answer.']]
                    self.assertEqual(json.loads(page.select_one('#voice-checkpoint').string)['transcript'], turns)
                    self.assertIsNone(page.select_one('#start-voice'))
                    token = page.select_one('#voice-submission [name=csrf]')['value']
                    self.assertEqual(self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0')).status_code, 410)
                    submitted = self.guest.post('/interview', data=dict(csrf=token, sequence=1,
                                                                         transcript=json.dumps(turns)))
                    self.assertEqual(submitted.location, '/interview/thanks')
                    with self.store.card(self.slug) as entries:
                        [saved] = [item for item in entries.values() if item.speaker == role and item.status == 'Draft ready']
                        self.assertEqual((saved.fighter, saved.opponent), ('Jayden Allanach', 'Ryan Harwell'))
                        self.assertEqual(saved.transcript, turns)
            self.assertEqual(provider.call_count, 2)

    def test_long_conversation_with_many_short_turns_keeps_every_word(self):
        token = self.accept(0)
        with patch('interview_preview.create_voice_session', return_value=('long', 'answer')), patch('interview_preview.Timer'):
            self.guest.post(self.connect, data=dict(csrf=token, sdp='v=0'))
        turns = [['Interviewer' if i % 2 else 'Fighter', '格闘技' * 20] for i in range(300)]
        data = dict(csrf=token, transcript=json.dumps(turns, ensure_ascii=False), sequence=500)
        self.assertEqual(self.guest.post('/interview/checkpoint', data=data).status_code, 204)
        self.assertEqual(self.guest.post('/interview', data=data).location, '/interview/thanks')
        with self.store.card(self.slug) as entries:
            self.assertEqual(next(row for row in entries.values() if row.voice_session_id == 'long').transcript, turns)

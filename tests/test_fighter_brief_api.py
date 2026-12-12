from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from amateur_coverage import COVERAGE
from amateur_events import PACIFIC
from interview_preview import create_preview_app
from interview_storage import FighterBrief
from local_interview_store import LocalInterviewStore
from nationwide import save_scan
from nationwide_store import NationwideStore


class FighterBriefApiTests(unittest.TestCase):
    queue = '/api/fighter-briefs/queue'
    submit = '/api/fighter-briefs'
    slug = 'brief-test-card'
    key = 'test-key-for-the-fighter-briefs-api-only'

    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.private = folder / 'private.db'
        self.today = datetime.now(PACIFIC).date()
        digest = sha256(self.key.encode()).hexdigest()
        with patch.dict('os.environ', {'HOTDOG_BRIEFS_API_KEY_HASHES': json.dumps({'test': digest})}):
            app = create_preview_app(folder / 'news.db', database_url='', local_interview_db=self.private)
        nationwide = NationwideStore(folder / 'regional.db', sqlite=True)
        nationwide.initialize()
        stamp = int(time())
        card = dict(name='Brief Test Invitational', date=(self.today + timedelta(days=3)).isoformat(),
                    state='nv', category='mma', venue='Example Arena', source='Official card',
                    url='https://example.org/card')
        save_scan(nationwide, 'test', {self.slug: card}, stamp)
        with nationwide.transaction(write=True) as db:
            fingerprint = db('SELECT fingerprint FROM nationwide_cards WHERE slug=?', (self.slug,)).fetchone()[0]
            pairs = [('Avery Red', 'Jordan Blue'), ('Open Slot', 'TBD')]
            lineup = [dict(number=number, red=red, blue=blue, details='') for number, (red, blue) in enumerate(pairs, 1)]
            db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)', (self.slug, fingerprint, json.dumps(lineup), stamp))
        app.extensions['nationwide'] = nationwide
        self.client = app.test_client()
        self.headers = {'Authorization': f'Bearer {self.key}'}
        self.store = LocalInterviewStore(self.private, COVERAGE)

    def test_key_limits_access_and_queue_contains_only_missing_confirmed_fighters(self):
        self.assertEqual(self.client.get(self.queue).status_code, 401)
        self.assertEqual(self.client.get(self.queue + '?key=' + self.key).status_code, 401)
        self.assertEqual(self.client.get('/interview-desk/fighters', headers=self.headers).status_code, 302)
        self.assertEqual(self.client.get(self.queue + '?days=invalid', headers=self.headers).status_code, 400)
        self.store.submit_briefs(self.slug, {'Avery Red': FighterBrief('Jordan Blue', 'Existing brief', self.today)})
        response = self.client.get(self.queue + '?state=nv&days=7&event=' + self.slug, headers=self.headers)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        card, = response.json['cards']
        self.assertEqual(card['event'], self.slug)
        self.assertEqual(card['fighters'], [{'fighter': 'Jordan Blue', 'opponent': 'Avery Red'}])
        self.assertNotIn(b'Existing brief', response.data)
        self.assertEqual(self.client.get(self.queue + '?state=ca&event=' + self.slug, headers=self.headers).json['cards'], [])

    def test_submission_saves_matched_briefs_and_can_be_retried(self):
        self.store.submit_briefs(self.slug, {'Avery Red': FighterBrief('Jordan Blue', 'Human edits', self.today)})
        template = dict(verified_on=self.today.isoformat(), background='Verified interview background.',
                        questions=['What changed in camp?'], sources=['https://example.org/card'])
        payload = dict(event=self.slug, briefs=[
            dict(template, fighter='Avery Red', opponent='Jordan Blue'),
            dict(template, fighter='Jordan Blue', opponent='Avery Red'),
            dict(template, fighter='Open Slot', opponent='TBD'),
        ])
        self.assertEqual(self.client.post(self.submit, json=payload).status_code, 401)
        saved = self.client.post(self.submit, json=payload, headers=self.headers)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json['saved'], ['Jordan Blue'])
        self.assertEqual(saved.json['already_on_file'], ['Avery Red'])
        self.assertEqual(saved.json['roster_mismatches'], ['Open Slot'])
        self.assertEqual(self.store.brief_records(self.slug, {'Avery Red': 'Jordan Blue'})['Avery Red'].text, 'Human edits')
        retry = self.client.post(self.submit, json=payload, headers=self.headers)
        self.assertEqual(retry.json['saved'], [])
        self.assertEqual(self.client.get(self.queue + '?event=' + self.slug, headers=self.headers).json['cards'], [])

    def single_brief(self, **fields):
        row = dict(fighter='Avery Red', opponent='Jordan Blue', verified_on=self.today.isoformat(),
                   background='Verified interview background.', questions=['What changed in camp?'],
                   sources=['https://example.org/card'])
        return dict(event=self.slug, briefs=[dict(row, **fields)])

    def test_held_matchups_are_excluded_from_queue_and_submission(self):
        with patch.dict('amateur_events.COVERAGE', {
            self.slug: {'research_holds': [(' avery red ', 'Jordan Blue')]},
        }):
            queued = self.client.get(self.queue + '?event=' + self.slug, headers=self.headers)
            self.assertEqual(queued.json['cards'], [])
            submission = self.client.post(self.submit, json=self.single_brief(), headers=self.headers)
        self.assertEqual(submission.json['saved'], [])
        self.assertEqual(submission.json['roster_mismatches'], ['Avery Red'])

    def test_opponent_change_does_not_overwrite_concurrent_staff_edit(self):
        self.store.submit_briefs(self.slug, {
            'Avery Red': FighterBrief('Original Opponent', 'Previous roster brief.', self.today),
        })
        submit = LocalInterviewStore.submit_missing_briefs

        def concurrent_edit(store, slug, updates, previous):
            self.store.submit_briefs(slug, {
                'Avery Red': FighterBrief('Late Replacement', 'New staff research.', self.today),
            })
            return submit(store, slug, updates, previous)

        with patch.object(LocalInterviewStore, 'submit_missing_briefs', concurrent_edit):
            response = self.client.post(self.submit, json=self.single_brief(), headers=self.headers)
        self.assertEqual(response.json['saved'], [])
        self.assertEqual(response.json['conflicts'], ['Avery Red'])
        brief = self.store.stored_briefs(self.slug)['Avery Red']
        self.assertEqual((brief.opponent, brief.text), ('Late Replacement', 'New staff research.'))

    def test_malformed_json_and_invalid_unicode_return_json_errors(self):
        for body in ('[' * 1500 + '0' + ']' * 1500, json.dumps(self.single_brief(background='Invalid \ud800'))):
            with self.subTest(body=body[:30]):
                response = self.client.post(self.submit, data=body, content_type='application/json',
                                            headers=self.headers)
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)
        self.assertEqual(self.store.stored_briefs(self.slug), {})

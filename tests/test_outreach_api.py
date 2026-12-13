from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from unittest.mock import patch

from amateur_events import PACIFIC
from interview_preview import create_preview_app
from nationwide import save_scan
from nationwide_store import NationwideStore


class OutreachApiTests(TestCase):
    endpoint = '/api/lineup-outreach'
    key = 'A' * 43

    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        with patch.dict('os.environ', {'HOTDOG_OUTREACH_KEY_SHA256': sha256(self.key.encode()).hexdigest()}):
            self.app = create_preview_app(directory / 'news.db', database_url='')
        self.client = self.app.test_client()
        self.headers = {'Authorization': 'Bearer ' + self.key}
        self.store = NationwideStore(directory / 'regional.db', sqlite=True)
        self.store.initialize()
        self.app.extensions['nationwide'] = self.store
        self.today = datetime.now(PACIFIC).date()

    def add_card(self, slug, days, **fields):
        card = dict(name=slug, date=(self.today + timedelta(days=days)).isoformat(), state='nv',
                    category='mma', venue='Test Arena', source='Promoter', url='https://example.org/card')
        card.update(fields)
        save_scan(self.store, slug, {slug: card}, int(time()))

    def test_scope_and_eligibility(self):
        self.add_card('soon', 14, organizer_email='coach@example.org')
        self.add_card('later', 65, organizer_email='promoter@example.org')
        self.add_card('no-contact', 18)
        self.add_card('already-asked', 21, organizer_email='events@example.org')
        self.add_card('past', -1, organizer_email='events@example.org')
        self.store.mark_lineup_request_sent('already-asked', int(time()))
        self.assertEqual(self.client.get(self.endpoint + '/queue').status_code, 401)
        self.assertEqual(self.client.get('/api/fighter-briefs/queue', headers=self.headers).status_code, 404)
        response = self.client.get(self.endpoint + '/queue', headers=self.headers)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertNotIn(b'@example.org', response.data)
        self.assertEqual({row['event']: row['status'] for row in response.json['cards']},
                         {'soon': 'Ready', 'later': 'Ready', 'no-contact': 'Needs contact',
                          'already-asked': 'Request sent'})
        draft = self.client.post(self.endpoint + '/claim', headers=self.headers).json['draft']
        self.assertEqual(draft['event'], 'soon')
        self.assertEqual(draft['from_address'], 'contact@hotdogfighting.com')
        self.assertEqual(draft['to'], 'coach@example.org')
        self.assertIn('confirmed bout lineup', draft['body'])
        self.assertIsNone(self.store.lineup_request('soon'))

    def test_concurrent_claim_creates_one_reservation_and_receipt_is_idempotent(self):
        self.add_card('only-card', 14, organizer_email='events@example.org')

        def claim(_):
            client = self.app.test_client()
            return client.post(self.endpoint + '/claim', headers=self.headers).json['draft']

        with ThreadPoolExecutor(max_workers=2) as pool:
            drafts = list(pool.map(claim, range(2)))
        draft, = [draft for draft in drafts if draft]
        self.assertEqual(self.client.post(self.endpoint + '/drafted', headers=self.headers, json={}).status_code, 400)
        info = {'reservation': draft['reservation'], 'draft_id': 'r100'}
        for _ in range(2):
            self.assertTrue(self.client.post(self.endpoint + '/drafted', headers=self.headers, json=info).json['recorded'])
        self.assertEqual(self.client.post(self.endpoint + '/drafted', headers=self.headers,
                                          json=dict(info, draft_id='r101')).status_code, 409)
        self.assertIsNone(claim(None))
        self.assertEqual(self.store.lineup_draft('only-card'), ('r100',))
        self.assertIsNone(self.store.lineup_request('only-card'))

    def test_cloud_promoter_email_becomes_eligible_while_lineup_and_referral_stay_private(self):
        self.add_card('research-card', 14)
        day = (self.today + timedelta(days=14)).isoformat()
        contact = dict(event='research-card', date=day, kind='promoter', name='Example Promotions',
                       email='matchmaker@example.org', instagram='@example_mma', source_url='https://example.org/about')
        contacts = self.endpoint + '/contacts'
        self.assertEqual(self.client.post(contacts, json=contact).status_code, 401)
        self.assertEqual(self.client.post(contacts, json=dict(contact, date='2099-01-01'),
                                          headers=self.headers).status_code, 409)
        for _ in range(2):
            outcome = self.client.post(contacts, json=contact, headers=self.headers).json
            self.assertTrue(outcome['email_saved_for_outreach'])
            self.assertFalse(outcome['saved_for_review'])
        referral = dict(contact, kind='venue', name='Example Arena', email='boxoffice@example.org')
        self.assertTrue(self.client.post(contacts, json=referral, headers=self.headers).json['saved_for_review'])
        self.assertEqual(self.store.outreach_records('research-card')[0][1], 'matchmaker@example.org')
        lineup = dict(event='research-card', date=day, source_url='https://example.org/card',
                      bouts=[dict(red='Alice Red', blue='Bob Blue', red_instagram='@alice_fights')])
        self.assertEqual(self.client.post(self.endpoint + '/lineups', headers=self.headers,
                                          json=dict(lineup, bouts=[dict(red='Alice Red', blue='TBD')])).status_code, 400)
        self.assertTrue(self.client.post(self.endpoint + '/lineups', json=lineup, headers=self.headers).json['saved_for_review'])
        self.assertIsNone(self.store.lineup('research-card'))
        self.assertNotIn(b'alice_fights', self.client.get('/regional/events/research-card').data)
        route = '/interview-desk/lineup-request/research-card'
        with self.client.session_transaction() as session:
            session.update(interview_owner=int(time()) + 600, csrf='test-only')
        page = self.client.get(route)
        self.assertIn(b'@example_mma', page.data)
        self.assertIn(b'@alice_fights', page.data)
        self.assertNotIn(b'Approve promoter email', page.data)
        self.assertFalse(self.store.outreach_submissions('research-card')['venue']['approved'])
        self.add_card('research-card', 14, organizer_email='scanner@example.org')
        draft = self.client.post(self.endpoint + '/claim', headers=self.headers).json['draft']
        self.assertEqual(draft['to'], 'matchmaker@example.org')

    def test_existing_cloud_submissions_activate_once_without_using_referrals(self):
        self.add_card('existing-promoter', 14)
        self.add_card('existing-referral', 15)
        day = (self.today + timedelta(days=14)).isoformat()
        data = dict(email='matchmaker@example.org', source_url='https://example.org/about')
        self.store.save_outreach_submission('existing-promoter', 'promoter', 'one', day, data)
        self.store.save_outreach_submission('existing-referral', 'venue', 'two',
                                            (self.today + timedelta(days=15)).isoformat(), data)
        self.assertEqual(self.store.activate_saved_promoter_contacts(self.today.isoformat()), 1)
        self.assertEqual(self.store.activate_saved_promoter_contacts(self.today.isoformat()), 0)
        self.assertEqual(self.store.outreach_records('existing-promoter')[0][1], 'matchmaker@example.org')
        self.assertEqual(self.store.outreach_records('existing-referral'), [])
        self.assertIsNone(self.store.lineup_draft('existing-promoter'))

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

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
    other = 'another-scope-for-the-fighter-briefs-api-only'

    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.private = folder / 'private.db'
        self.today = datetime.now(PACIFIC).date()
        digest = sha256(self.key.encode()).hexdigest()
        keys = {'test': digest, 'other': sha256(self.other.encode()).hexdigest()}
        with patch.dict('os.environ', {'HOTDOG_BRIEFS_API_KEY_HASHES': json.dumps(keys)}):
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
        self.other_headers = {'Authorization': f'Bearer {self.other}'}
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

        def concurrent_edit(store, slug, updates, previous, **assignment):
            self.store.submit_briefs(slug, {
                'Avery Red': FighterBrief('Late Replacement', 'New staff research.', self.today),
            })
            return submit(store, slug, updates, previous, **assignment)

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

    def claim(self, headers=None, **filters):
        response = self.client.post(self.submit + '/claim', json={'event': self.slug, **filters},
                                    headers=headers or self.headers)
        self.assertEqual(response.status_code, 200)
        return response.json['assignment']

    def test_claims_authenticate_and_validate_inputs_before_reserving(self):
        for path in ('/claim', '/release'):
            self.assertEqual(self.client.post(self.submit + path, json={}).status_code, 401)
        for invalid in ({'state': []}, {'event': None}, {'limit': True}, {'limit': 21}, {'days': -1}):
            response = self.client.post(self.submit + '/claim', json=invalid, headers=self.headers)
            self.assertEqual(response.status_code, 400)
        self.assertIsNone(self.claim(state='ca'))
        self.assertEqual(self.store.brief_assignment_totals(), [])

    def test_private_assignment_page_shows_lead_time_and_activity_without_credentials(self):
        desk = '/interview-desk/assignments'
        self.assertEqual(self.client.get(desk, headers=self.headers).status_code, 403)
        claim = self.claim()
        self.assertIsNotNone(claim)
        with self.client.session_transaction() as session:
            session.update(interview_owner=int(time()) + 600, csrf='test-only')
        shared = self.client.application.extensions['nationwide']
        card = dict(shared.card(self.slug)[1], name='Early prospect', date=(self.today + timedelta(days=21)).isoformat())
        save_scan(shared, 'fixture', {'early-mma': card}, int(time()))
        response = self.client.get(desk)
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertIn(b'21 days', response.data)
        self.assertIn(b'Early prospect', response.data)
        self.assertIn(b'Copy Dot instructions', response.data)
        self.assertIn(b'active', response.data.lower())
        self.assertNotIn(self.key.encode(), response.data)
        self.assertNotIn(claim['claim_id'].encode(), response.data)
        self.assertNotIn(b'Brief Test Invitational', response.data)
        self.assertEqual(self.client.get('/interview-desk/nationwide').status_code, 200)

    def test_concurrent_claims_and_retries_are_exclusive_and_fulfilment_is_attributed(self):
        def request_claim(headers):
            client = self.client.application.test_client()
            return client.post(self.submit + '/claim', json={'event': self.slug, 'limit': 1},
                               headers=headers).json['assignment']

        with ThreadPoolExecutor(max_workers=2) as pool:
            mine, theirs = pool.map(request_claim, [self.headers, self.other_headers])
        self.assertNotEqual(mine['fighters'], theirs['fighters'])
        self.assertEqual(self.claim(), mine)
        self.assertEqual(mine['priority'], 'fight-week')
        self.assertNotIn('contributor', mine)
        payload = self.single_brief(**mine['fighters'][0])
        name = mine['fighters'][0]['fighter']
        for token in (None, mine['claim_id'], theirs['claim_id']):
            other = dict(payload, claim_id=token) if token else payload
            result = self.client.post(self.submit, json=other, headers=self.other_headers)
            self.assertEqual(result.json['conflicts'], [name])
        payload['claim_id'] = mine['claim_id']
        self.assertEqual(self.client.post(self.submit, json=payload, headers=self.headers).json['saved'], [name])
        retry = self.client.post(self.submit, json=payload, headers=self.headers)
        self.assertEqual(retry.json['already_on_file'], [name])
        self.assertIsNone(self.claim())
        self.assertEqual(self.store.brief_contributors(self.slug), {name: 'test'})
        self.assertEqual(self.store.brief_assignment_totals(), [
            dict(contributor='other', active=1, deferred=0, submitted=0),
            dict(contributor='test', active=0, deferred=0, submitted=1),
        ])

    def test_calendar_aliases_do_not_duplicate_automatic_research_or_skip_the_other_corner(self):
        shared = self.client.application.extensions['nationwide']
        stamp = int(time())
        alias = dict(shared.card(self.slug)[1], name='Second calendar listing')
        save_scan(shared, 'another-source', {'second-listing': alias}, stamp)
        with shared.transaction(write=True) as db:
            db('''INSERT INTO nationwide_lineups SELECT c.slug,c.fingerprint,l.lineup,l.first_seen
                  FROM nationwide_cards c, nationwide_lineups l WHERE c.slug='second-listing' AND l.slug=?''',
               (self.slug,))
        fixtures = dict(event='', state='nv', days=3)
        with patch('regional_desk_cards.LocalCards.catalog', return_value={}):
            task = self.claim(**fixtures)
            self.assertEqual(len(task['fighters']), 2)
            self.assertIsNone(self.claim(self.other_headers, **fixtures))
            self.assertEqual(task, self.claim(**fixtures))
            data = dict(self.single_brief(), event=task['event'], claim_id=task['claim_id'])
            self.assertEqual(self.client.post(self.submit, json=data, headers=self.headers).json['saved'], ['Avery Red'])
            self.assertEqual([f['fighter'] for f in self.claim(**fixtures)['fighters']], ['Jordan Blue'])
            self.assertIsNone(self.claim(self.other_headers, **fixtures))
            queue = self.client.get(self.queue + '?state=nv&days=4', headers=self.headers).json['cards']
            self.assertEqual([f['fighter'] for c in queue for f in c['fighters']], ['Jordan Blue'])

    def test_desk_groups_alternate_listings_keeps_contact_and_excludes_placeholder_bouts(self):
        shared = self.client.application.extensions['nationwide']
        day = (self.today + timedelta(days=21)).isoformat()
        card = dict(shared.card(self.slug)[1], name='WFC 201 - Live MMA', date=day)
        save_scan(shared, 'fixtures', {
            'arena': dict(card, name='WFC 201 at Cedar Crossing', organizer_email='test@example.org'),
            'roster': card, 'different': dict(card, name='WFC 202 at Cedar Crossing'),
            'other': dict(card, name='WFC 201', state='az'),
            'commission': dict(card, name='Promoter "MAIN STAGE MMA" and boxing'),
            'registry': dict(card, name='Main Stage MMA'),
            'club-one': dict(card, name='Amateur Boxing', category='boxing', venue='Club One'),
            'club-two': dict(card, name='Amateur Boxing', category='boxing', venue='Club Two'),
        }, int(time()))
        with shared.transaction(write=True) as db:
            db('''INSERT INTO nationwide_lineups SELECT c.slug,c.fingerprint,l.lineup,l.first_seen
                  FROM nationwide_cards c, nationwide_lineups l WHERE c.slug='roster' AND l.slug=?''',
               (self.slug,))
        with self.client.session_transaction() as session:
            session.update(interview_owner=int(time()) + 600, csrf='test-only')
        page = self.client.get('/interview-desk/assignments').get_data(as_text=True)
        self.assertEqual(page.count('21 days'), 6)
        self.assertIn('1 bout</a>', page)
        self.assertIn('card=roster', page)
        self.assertIn('/interview-desk/outreach/arena', page)
        self.assertEqual(page.count('Also listed as'), 2)

    def test_assignment_lineup_sort_and_filter_use_confirmed_bout_counts(self):
        nationwide = self.client.application.extensions['nationwide']
        stamp = int(time())
        seed = nationwide.card(self.slug)[1]
        for slug, days, count in [('first', 14, 2), ('second', 15, 10), ('pending', 16, 0),
                                  ('later', 55, 3), ('later-pending', 56, 0)]:
            card = dict(seed, name=slug, date=(self.today + timedelta(days=days)).isoformat())
            save_scan(nationwide, 'fixture', {slug: card}, stamp)
            lineup = [dict(number=i, red=f'Red Fighter {i}', blue=f'Blue Fighter {i}', details='')
                      for i in range(1, count + 1)]
            with nationwide.transaction(write=True) as db:
                db('''INSERT INTO nationwide_lineups SELECT slug, fingerprint, ?, ?
                      FROM nationwide_cards WHERE slug=?''', (json.dumps(lineup), stamp, slug))
        with self.client.session_transaction() as session:
            session.update(interview_owner=stamp + 600, csrf='test-only')
        path = '/interview-desk/assignments'
        for query, expected, direction in [
            ('?sort=bouts', ['second', 'first', 'pending'], 'descending'),
            ('?sort=bouts&direction=asc', ['pending', 'first', 'second'], 'ascending'),
            ('?sort=bouts&lineup=confirmed', ['second', 'first'], 'descending'),
        ]:
            page = BeautifulSoup(self.client.get(path + query).data, 'html.parser')
            self.assertEqual([row.a.get_text(strip=True) for row in page.select('#pitch-now tbody tr')], expected)
            header = page.select_one('#pitch-now th[aria-sort]')
            self.assertEqual(header['aria-sort'], direction)
            self.assertIn('Lineup', header.get_text())
            if 'lineup=confirmed' in query:
                self.assertIn('lineup=confirmed', header.a['href'])
                self.assertEqual([row.a.get_text(strip=True) for row in page.select('#plan-ahead tbody tr')], ['later'])

    def test_partial_resume_release_deferral_and_expiry(self):
        now = int(time())
        with patch('brief_assignments.time', return_value=now):
            mine = self.claim()
            self.assertEqual(len(mine['fighters']), 2)
            token = dict(claim_id=mine['claim_id'])
            payload = dict(self.single_brief(), **token)
            self.client.post(self.submit, json=payload, headers=self.headers)
            resume = self.claim()
            self.assertEqual(resume['claim_id'], mine['claim_id'])
            self.assertEqual([row['fighter'] for row in resume['fighters']], ['Jordan Blue'])
            for headers, expected in ((self.other_headers, 0), (self.headers, 1), (self.headers, 0)):
                result = self.client.post(self.submit + '/release', json=token, headers=headers)
                self.assertEqual(result.json['released'], expected)
            self.assertIsNone(self.claim(self.other_headers))
            self.assertEqual(self.store.brief_assignment_totals()[0]['deferred'], 1)
        with patch('brief_assignments.time', return_value=now + 86400):
            fresh = self.claim(self.other_headers)
            self.assertEqual(fresh['fighters'], resume['fighters'])
        with patch('brief_assignments.time', return_value=now + 86400 + 7200):
            payload = self.single_brief(**fresh['fighters'][0])
            payload['claim_id'] = fresh['claim_id']
            response = self.client.post(self.submit, json=payload, headers=self.other_headers)
            self.assertEqual(response.json['conflicts'], ['Jordan Blue'])
            self.assertNotEqual(self.claim()['claim_id'], fresh['claim_id'])

    def test_pending_lineup_request_tracks_promoter_reply_without_publishing_it(self):
        shared = self.client.application.extensions['nationwide']
        stamp = int(time())
        card = dict(shared.card(self.slug)[1], name='Pending Bout Card',
                    date=(self.today + timedelta(days=21)).isoformat())
        save_scan(shared, 'fixture', {'pending-card': card}, stamp)
        route = '/interview-desk/lineup-request/pending-card'
        self.assertEqual(self.client.get(route).status_code, 302)
        with self.client.session_transaction() as session:
            session['csrf'] = 'test-only'
        self.assertEqual(self.client.post(route, data={'action': 'sent', 'csrf': 'test-only'}).status_code, 403)
        with self.client.session_transaction() as session:
            session.update(interview_owner=stamp + 600, csrf='test-only')
        listing = self.client.get('/interview-desk/assignments?lineup=pending')
        self.assertIn(f'href="{route}"'.encode(), listing.data)
        page = self.client.get(route)
        self.assertIn(b'Copy lineup request', page.data)
        self.assertIn(b'Find the official public promoter contact', page.data)
        self.assertIn(b'No promoter email on file', page.data)
        with patch('desk_outreach.time', return_value=stamp):
            self.assertEqual(self.client.post(route, data={'action': 'sent', 'csrf': 'bad'}).status_code, 400)
            self.assertEqual(self.client.post(route, data={'action': 'sent', 'csrf': 'test-only'}).status_code, 303)
            self.assertIn(b'Request sent', self.client.get(route).data)
        with patch('desk_outreach.time', return_value=stamp + 3 * 86400):
            self.assertIn(b'Mark follow-up sent', self.client.get(route).data)
        reply = {'csrf': 'test-only', 'action': 'reply', 'note': 'Private reply notes from promoter.',
                 'lineup_url': 'https://example.org/confirmed-card'}
        self.assertEqual(self.client.post(route, data=dict(reply, lineup_url='javascript:alert(1)')).status_code, 400)
        self.assertEqual(self.client.post(route, data=reply).status_code, 303)
        self.assertIn(b'Reply recorded', self.client.get('/interview-desk/assignments?lineup=pending').data)
        self.assertIn(b'Private reply notes from promoter.', self.client.get(route).data)
        self.assertNotIn(b'Private reply notes from promoter.', self.client.get('/regional/events/pending-card').data)
        self.assertIsNone(self.claim(event='pending-card'))

    def test_outreach_before_fight_week_and_advance_and_never_claim_today(self):
        nationwide = self.client.application.extensions['nationwide']
        stamp = int(time())
        dates = dict(today=0, tomorrow=1, prime=7, later=40, far=90, outside=91)
        cards = {slug: dict(name=slug, date=(self.today + timedelta(days=days)).isoformat(),
                            state='ny', category='mma', venue='Test venue', source='Commission',
                            url='https://example.org/' + slug) for slug, days in dates.items()}
        save_scan(nationwide, 'assignments', cards, stamp)
        lineup = [dict(number=1, red='Avery Red', blue='Jordan Blue', details=''),
                  dict(number=2, red='Morgan Green', blue='Robin White', details='Title bout')]
        with nationwide.transaction(write=True) as db:
            for slug in cards:
                db('''INSERT INTO nationwide_lineups SELECT slug, fingerprint, ?, ?
                    FROM nationwide_cards WHERE slug=?''', (json.dumps(lineup), stamp, slug))
        self.assertEqual(self.client.get(self.queue + '?state=ny', headers=self.headers).json['cards'][0]['event'],
                         'today')
        self.assertIsNone(self.claim(event='today'))
        for slug, priority in [('prime', 'outreach'), ('later', 'outreach'), ('tomorrow', 'fight-week'),
                               ('far', 'advance')]:
            assignment = self.claim(event='', state='ny')
            self.assertEqual((assignment['event'], assignment['priority']), (slug, priority))
            self.assertEqual(assignment['fighters'][0]['fighter'], 'Morgan Green')
            self.client.post(self.submit + '/release', json={'claim_id': assignment['claim_id']},
                             headers=self.headers)
        self.assertIsNone(self.claim(event='', state='ny'))

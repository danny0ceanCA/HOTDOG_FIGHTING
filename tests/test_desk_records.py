import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from werkzeug.security import generate_password_hash

from interview_preview import create_preview_app, DEMO_PASSCODE
from nationwide import save_scan
from nationwide_store import NationwideStore, OUTREACH_FOLLOW_UP_SECONDS


class DeskRecordsTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.password = 'Independent test credential'
        self.enterContext(patch.dict('os.environ', {
            'INTERVIEW_DESK_STAFF': json.dumps({'aiden': generate_password_hash(self.password, method='scrypt')}),
        }))
        self.app = create_preview_app(self.path, database_url='')
        self.client = self.app.test_client()

    def sign_in(self, username, password):
        path = '/interview-desk/login?next=records'
        page = BeautifulSoup(self.client.get(path).data, 'html.parser')
        token = page.select_one('[name=csrf]')['value']
        return self.client.post(path, data={'csrf': token, 'username': username, 'passcode': password})

    def test_named_staff_uses_full_desk_and_the_private_records_tab(self):
        self.assertTrue(self.client.get('/interview-desk/records').location.endswith('?next=records'))
        self.assertEqual(self.sign_in('aiden', DEMO_PASSCODE).status_code, 401)
        self.assertEqual(self.sign_in('Aiden', self.password).location, '/interview-desk/records')
        for path in ('/interview-desk', '/interview-desk/analytics', '/interview-desk/spotlight',
                     '/interview-desk/battle-at-the-hive-5/articles'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        page = BeautifulSoup(self.client.get('/interview-desk/records?tab=events&state=ca&q=at+the+hive').data,
                             'html.parser')
        rows = page.select('.desk-record-table tbody tr')
        self.assertTrue(rows)
        self.assertTrue(all('California' in row.get_text() for row in rows))
        self.assertTrue(any('Battle at the Hive 5' in row.get_text() for row in rows))
        self.assertIn('Published', self.client.get('/interview-desk/records?tab=coverage').get_data(as_text=True))
        self.assertEqual(self.client.get('/interview-desk/records?tab=promoters').status_code, 200)

    def test_revoked_staff_cookie_loses_access_and_owner_still_signs_in(self):
        self.assertEqual(self.sign_in('aiden', self.password).status_code, 302)
        cookie = self.client.get_cookie(self.app.config['SESSION_COOKIE_NAME'])
        with patch.dict('os.environ', {'INTERVIEW_DESK_STAFF': '{}'}):
            revoked = create_preview_app(self.path, database_url='')
        revoked.secret_key = self.app.secret_key
        self.client = revoked.test_client()
        self.client.set_cookie(cookie.key, cookie.value, domain=cookie.domain)
        self.assertTrue(self.client.get('/interview-desk/records').location.endswith('?next=records'))
        self.assertEqual(self.sign_in('', DEMO_PASSCODE).location, '/interview-desk/records')

    def test_outreach_workspace_tracks_contact_through_reply(self):
        slug = 'outreach-test'
        route = '/interview-desk/outreach/' + slug
        now = int(time())
        store = NationwideStore(self.path.with_name('outreach.db'), sqlite=True)
        store.initialize()
        save_scan(store, 'test', {slug: dict(name='Example Invitational', date='2099-02-10',
                  state='nv', category='mma', venue='Example Hall', source='Official promoter',
                  url='https://example.org/event', organizer_email='promoter@example.org')}, now)
        self.app.extensions['nationwide'] = store
        self.assertEqual(self.client.get(route).status_code, 302)
        self.sign_in('Aiden', self.password)
        for path in ('/interview-desk', '/interview-desk/events', '/interview-desk/promoters',
                     '/interview-desk/coverage', '/interview-desk/outreach'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertIn(b'promoter@example.org', self.client.get('/interview-desk/promoters?state=nv').data)
        self.assertNotIn(b'Example Invitational', self.client.get('/interview-desk/outreach?state=ca').data)
        response = self.client.get(route)
        token = BeautifulSoup(response.data, 'html.parser').select_one('[name=csrf]')['value']
        self.assertIn(b'utm_campaign=regional_outreach', response.data)
        self.assertEqual(self.client.post(route, data={'action': 'claim', 'csrf': 'bad'}).status_code, 400)

        def record(action, **fields):
            result = self.client.post(route, data={'action': action, 'csrf': token, **fields})
            self.assertEqual(result.status_code, 303)
            return self.client.get(result.location).data

        with patch('desk_outreach.time', return_value=now):
            self.assertIn(b'Mark email sent', record('claim'))
            self.assertIn(b'Follow-up due', record('sent'))
        with patch('desk_outreach.time', return_value=now + OUTREACH_FOLLOW_UP_SECONDS):
            self.assertIn(b'Mark follow-up sent', self.client.get(route).data)
            self.assertNotIn(b'Mark follow-up sent', record('followup'))
            self.assertIn(b'Lineup confirmed', record('reply', note='Lineup confirmed'))
        self.assertEqual(store.mark_followed_up(slug, now + 2 * OUTREACH_FOLLOW_UP_SECONDS), 0)
        self.assertNotIn(b'Lineup confirmed', self.client.get('/regional/events/' + slug).data)

    def test_analytics_reuses_nationwide_data_across_cards(self):
        self.assertEqual(self.sign_in('aiden', self.password).status_code, 302)

        class NationwideSnapshot:
            def cards(self):
                return {}

            def lineups(self):
                return {}

            def articles(self):
                return {}

        with patch.dict(self.app.extensions, {'nationwide': NationwideSnapshot()}):
            response = self.client.get('/interview-desk/analytics')
        self.assertEqual(response.status_code, 200)

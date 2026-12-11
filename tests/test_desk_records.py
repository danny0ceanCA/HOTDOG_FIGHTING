import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from werkzeug.security import generate_password_hash

from interview_preview import create_preview_app, DEMO_PASSCODE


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

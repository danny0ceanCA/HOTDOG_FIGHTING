import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app import create_app
from interview_preview import enable_production_interview_desk
from interview_storage import InterviewStore


class InterviewPrivacyTests(unittest.TestCase):
    base = 'https://hotdogfighting.com'
    desk = '/interview-desk'
    login = '/interview-desk/login'
    submission = '/fighter-briefs'
    owner_key = 'owner-test-passcode'
    submission_key = 'dot-test-passcode'
    invite_action = '/interview-desk/battle-at-the-hive-5/invites'

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = create_app(Path(folder.name) / 'news.db')
        self.enterContext(patch('interview_preview.InterviewStore',
                                side_effect=lambda _, events: InterviewStore('', events)))
        with patch.dict(os.environ, {
            'INTERVIEW_DATABASE_URL': 'test-database',
            'INTERVIEW_SESSION_KEY': 'interview-privacy-test-secret-abcdef',
            'INTERVIEW_OWNER_KEY_HASH': hashlib.sha256(self.owner_key.encode()).hexdigest(),
            'DOT_BRIEF_UPLOAD_KEY_HASH': hashlib.sha256(self.submission_key.encode()).hexdigest(),
        }):
            enable_production_interview_desk(app)
            self.owner = app.test_client()
            self.other = app.test_client()

    def csrf(self, client, path):
        page = client.get(path, base_url=self.base)
        return BeautifulSoup(page.data, 'html.parser').select_one('[name=csrf]')['value']

    def login_owner(self, key):
        return self.owner.post(self.login, base_url=self.base,
                               data={'csrf': self.csrf(self.owner, self.login), 'passcode': key})

    def test_production_owner_requires_an_independent_passcode(self):
        page = self.other.get(self.login, base_url=self.base)
        self.assertNotIn(b'frank-preview', page.data)
        self.assertIn('Secure', page.headers['Set-Cookie'])
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        self.assertEqual(self.login_owner('frank-preview').status_code, 401)
        self.assertEqual(self.login_owner(self.submission_key).status_code, 401)
        self.assertEqual(self.login_owner(self.owner_key).status_code, 302)
        self.assertEqual(self.owner.get(self.desk, base_url=self.base).status_code, 200)

    def test_dot_sign_in_cannot_access_invites_or_drafts(self):
        response = self.other.post(self.submission, base_url=self.base, data={
            'csrf': self.csrf(self.other, self.submission), 'action': 'sign-in', 'upload_key': self.submission_key,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.other.get(self.desk, base_url=self.base).location, self.login)
        self.assertEqual(self.other.post(self.invite_action, base_url=self.base, data={
            'csrf': self.csrf(self.other, self.submission), 'fighters': '0',
        }).status_code, 403)
        self.assertEqual(self.other.get('/interview-desk/battle-at-the-hive-5/0/review',
                                        base_url=self.base).status_code, 403)

    def test_fighter_link_is_single_use_and_confers_only_interview_access(self):
        self.login_owner(self.owner_key)
        response = self.owner.post(self.invite_action, base_url=self.base, follow_redirects=True,
                                   data={'csrf': self.csrf(self.owner, self.desk), 'fighters': '0'})
        desk = BeautifulSoup(response.data, 'html.parser')
        invite = urlsplit(desk.find('a', string='Open fighter view')['href'])
        self.assertEqual(invite.netloc, 'hotdogfighting.com')
        started = self.other.post(invite.path, base_url=self.base,
                                  data={'csrf': self.csrf(self.other, invite.path), 'consent': 'yes'})
        self.assertEqual(started.location, '/interview')
        self.assertEqual(self.owner.get(invite.path, base_url=self.base).status_code, 410)
        self.assertEqual(self.other.get(self.desk, base_url=self.base).location, self.login)
        self.assertEqual(self.other.get('/amateur/events/battle-at-the-hive-5/interviews/0',
                                        base_url=self.base).status_code, 404)

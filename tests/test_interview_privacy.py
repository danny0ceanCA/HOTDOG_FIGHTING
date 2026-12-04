import hashlib
import os
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app import create_app
from amateur_coverage import COVERAGE
from interview_preview import enable_production_interview_desk, interview_article_key
from interview_storage import Interview, InterviewStore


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
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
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

    def test_publication_records_first_publish_time_and_california_day(self):
        slug = 'battle-at-the-hive-5'
        bout = ('Jayden Allanach', 'Ryan Harwell')
        with self.store.card(slug, write=True) as entries:
            entries[bout] = Interview(*bout, status='Draft ready')
        self.login_owner(self.owner_key)
        path = f'/interview-desk/{slug}/0/review'
        data = {'csrf': self.csrf(self.owner, path), 'title': 'Fight night', 'body': 'The interview.'}
        self.owner.post(path, base_url=self.base, data=dict(data, action='save'))
        with self.store.card(slug) as entries:
            self.assertIsNone(entries[bout].published_on)

        instant = datetime(2026, 12, 4, 2, tzinfo=timezone.utc)
        with patch('interview_preview.datetime') as clock:
            clock.now.return_value = instant
            response = self.owner.post(path, base_url=self.base, data=dict(data, action='publish'))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(self.owner.post(path, base_url=self.base, data=dict(data, action='publish')).status_code, 404)
            clock.now.assert_called_once_with(timezone.utc)
        with self.store.card(slug) as entries:
            self.assertEqual(entries[bout].published_at, instant.isoformat())
            self.assertEqual(entries[bout].published_on, date(2026, 12, 3))
        published = self.other.get(response.location, base_url=self.base)
        self.assertEqual(published.status_code, 200)
        article = BeautifulSoup(published.data, 'html.parser').select_one('main article')
        self.assertEqual(article.h1.get_text(strip=True), 'Fight night')
        self.assertIsNotNone(article.find('time', datetime='2026-12-03'))
        self.assertEqual(article.select_one('[data-share-path]')['data-share-path'], urlsplit(response.location).path)
        self.assertIsNotNone(article.find('a', href=f'/regional/events/{slug}#bout-1'))
        # Rows written before publication tracking have no publication field in details.
        self.assertIsNone(Interview(*bout, status='Published').published_on)

    def test_boxing_interview_uses_the_same_public_card_as_editorial_coverage(self):
        slug = 'boxing-692278'
        pair = ('Red Corner', 'Blue Corner')
        roster = dict(title='Original roster title', sport='Amateur Boxing', bouts=[(*pair, 140, None)])
        with patch.dict(COVERAGE, {slug: roster}):
            store = InterviewStore('', COVERAGE)
            with store.card(slug, write=True) as entries:
                entries[pair] = Interview(*pair, status='Published', title='Boxing interview',
                                          body='Opening paragraph.\n\n“A quote.”', published_at='2026-12-03T18:00:00+00:00')
            with patch('interview_preview.InterviewStore', return_value=store):
                path = f'/regional/events/{slug}/interviews/{interview_article_key(Interview(*pair))}'
                page = BeautifulSoup(self.other.get(path, base_url=self.base).data, 'html.parser')
                self.assertEqual(page.select_one('.story-event-name').get_text(strip=True), 'War in the Bay 2')
                self.assertIsNotNone(page.select_one('.story-masthead a[href="/regional/boxing"]'))
                self.assertEqual(page.select_one('.story-prose blockquote').get_text(strip=True), '“A quote.”')
                self.assertEqual(page.select_one('.story-dateline time')['datetime'], '2026-12-03')
                self.assertEqual(page.select_one('[data-share-path]')['data-share-path'], path)
                listing = BeautifulSoup(self.other.get('/regional/boxing', base_url=self.base).data, 'html.parser')
                card = listing.select_one('#amateur-boxing .regional-story-card')
                self.assertEqual(card.select_one('.story-card-event a').get_text(strip=True), 'War in the Bay 2')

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

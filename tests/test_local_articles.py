from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bs4 import BeautifulSoup

from app import create_app
from interview_preview import create_preview_app, DEMO_PASSCODE


class LocalEditorialTests(unittest.TestCase):
    hive = 'battle-at-the-hive-5'
    boxing = 'boxing-692278'

    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.app = create_preview_app(self.db, database_url='')
        self.owner = self.app.test_client()
        self.reader = self.app.test_client()
        token = self.token(self.owner.get('/interview-desk/login'))
        self.owner.post('/interview-desk/login', data={'passcode': DEMO_PASSCODE, 'csrf': token})
        with self.owner.session_transaction() as session:
            self.csrf = session.setdefault('csrf', 'owner-form')

    @staticmethod
    def token(response):
        return BeautifulSoup(response.data, 'html.parser').select_one('input[name=csrf]')['value']

    def payload(self, action, version, **values):
        return dict(dict(csrf=self.csrf, version=version, title='Weigh-in report', type='Report',
                         summary='The card in brief.', body='A ringside account.', action=action), **values)

    def test_lifecycle_across_sports_and_isolated_production(self):
        for sport, slug in [('boxing', self.boxing), ('mma', self.hive)]:
            with self.subTest(sport=sport):
                desk = f'/interview-desk/{slug}/articles'
                card = f'/regional/events/{slug}'
                path = card + '/stories/weigh-in-report'
                saved = self.owner.post(desk + '/new', data=self.payload('save', 0))
                self.assertEqual(saved.status_code, 303)
                edit = saved.location
                self.assertIn(b'Weigh-in report', self.owner.get(edit).data)
                preview = edit.removesuffix('/edit') + '/preview'
                self.assertEqual(self.reader.get(preview).status_code, 403)
                saved_draft = BeautifulSoup(self.owner.get(preview).data, 'html.parser')
                self.assertEqual(saved_draft.h1.text, 'Weigh-in report')
                self.assertIsNone(saved_draft.select_one('#discussion, [data-share-path], [rel=canonical]'))
                self.assertIn(b'Weigh-in report', self.owner.get(desk).data)
                self.assertEqual(self.reader.get(path).status_code, 404)
                self.assertNotIn(path.encode(), self.reader.get(card).data)
                self.assertEqual(self.owner.post(edit, data=self.payload('publish', 1)).status_code, 303)
                article = BeautifulSoup(self.reader.get(path).data, 'html.parser')
                day = article.select_one('.article-dateline time')['datetime']
                self.assertIsInstance(date.fromisoformat(day), date)
                self.assertEqual(article.select_one('link[rel=canonical]')['href'], 'http://localhost' + path)
                self.assertEqual(article.select_one('[data-share-path] a')['href'], 'http://localhost' + path)
                self.assertIn(b'Copy local preview link', self.reader.get(path).data)
                card_page = BeautifulSoup(self.reader.get(card).data, 'html.parser')
                self.assertEqual(card_page.select_one('[data-share-path] a')['href'], 'http://localhost' + card)
                calendar = BeautifulSoup(self.reader.get('/regional/' + sport).data, 'html.parser')
                self.assertIsNotNone(calendar.select_one(f'#amateur-{sport} a[href="{path}"]'))
                note = 'We were cheering from the balcony.'
                self.assertEqual(self.reader.post(path + '/comments', data={
                    'csrf': self.token(self.reader.get(path)), 'body': note, 'display_name': 'Fan',
                }).status_code, 303)
                self.assertNotIn(note.encode(), self.reader.get(card).data)
                self.assertEqual(self.owner.post(edit, data=self.payload('save', 2, title='Revised headline')).status_code, 303)
                self.assertNotIn(b'Revised headline', self.reader.get(path).data)
                self.assertEqual(self.owner.post(edit, data=self.payload('publish', 2)).status_code, 409)
                self.assertEqual(self.owner.post(edit, data=self.payload('withdraw', 3)).status_code, 303)
                self.assertEqual(self.reader.get(path).status_code, 404)
                self.assertNotIn(path.encode(), self.reader.get(card).data)
                self.assertNotIn(path.encode(), self.reader.get('/regional/' + sport).data)
                self.assertEqual(self.owner.post(edit, data=self.payload('publish', 4, title='Revised headline')).status_code, 303)
                article = BeautifulSoup(self.reader.get(path).data, 'html.parser')
                self.assertEqual(article.h1.text, 'Revised headline')
                self.assertEqual(article.select_one('.article-dateline time')['datetime'], day)
                self.assertIn(note, article.select_one('#discussion').text)
                restarted = create_preview_app(self.db, database_url='').test_client()
                self.assertIn(b'Revised headline', restarted.get(path).data)
                production = create_app(self.db, discussion_database_url='').test_client()
                self.assertEqual(production.get(path).status_code, 404)
                self.assertEqual(production.get(desk).status_code, 404)

    def test_seed_revision_and_owner_controls(self):
        desk = f'/interview-desk/{self.hive}/articles'
        edit = desk + '/first-time-fan/edit'
        public = f'/regional/events/{self.hive}/stories/first-time-fan'
        self.assertEqual(self.reader.get(edit).status_code, 403)
        page = self.owner.get(edit)
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b'analytics.js', page.data)
        self.assertIn('no-store', page.headers['Cache-Control'])
        self.assertEqual(self.owner.post(edit, data=self.payload('publish', 0, csrf='')).status_code, 400)
        self.assertEqual(self.owner.post(desk + '/new', data=self.payload('publish', 0, story_slug='first-time-fan')).status_code, 409)
        self.assertEqual(self.owner.post(edit, data=self.payload('publish', 0, body='')).status_code, 422)
        self.assertEqual(self.owner.post(edit, data=self.payload('save', 0)).status_code, 303)
        original = self.reader.get(public)
        self.assertIn(b'A First-Time Fan', original.data)
        self.assertIn(('https://hotdogfighting.com' + public).encode(), original.data)
        self.assertEqual(self.owner.post(edit, data=self.payload('publish', 1)).status_code, 303)
        revised = self.reader.get(public)
        self.assertIn(b'Weigh-in report', revised.data)
        self.assertIn(b'2026-12-03', revised.data)
        self.assertIn(('http://localhost' + public).encode(), revised.data)

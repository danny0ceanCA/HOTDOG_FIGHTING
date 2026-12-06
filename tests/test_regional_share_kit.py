from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import interview_article_key, register_interview_desk
from interview_storage import Interview, InterviewStore


class RegionalShareKitTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.app = create_app(Path(folder) / 'news.db', discussion_database_url='')
        self.store = InterviewStore('', COVERAGE)
        register_interview_desk(self.app, '', 'hash', local_store=self.store)
        self.client = self.app.test_client()
        self.guest = Interview('Jayden Allanach', 'Ryan Harwell', status='Published',
                               title='A second camp together', body='“A second camp together.”',
                               transcript=[('Interviewer', 'private question'),
                                           ('Fighter', 'A second camp together. Private rest of answer.')])
        self.pair = self.guest.fighter, self.guest.opponent
        with self.store.card(self.slug, write=True) as entries:
            entries[self.pair] = self.guest
        self.key = interview_article_key(self.guest)
        self.path = f'/interview-desk/{self.slug}/share-kit/{self.key}'
        self.article = f'/regional/events/{self.slug}/interviews/{self.key}'

    def owner(self):
        with self.client.session_transaction() as session:
            session['interview_owner'] = time() + 600

    def test_available_only_to_owner_for_published_scope(self):
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.owner()
        self.assertEqual(self.client.get(self.path.replace(self.slug, 'unknown-card')).status_code, 404)
        response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertNotIn(b'Private rest of answer', response.data)
        self.assertNotIn(b'analytics.js', response.data)
        page = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual(page.select_one('[data-graphic-text]').text, '“A second camp together.”')
        self.assertIn(f'https://hotdogfighting.com{self.article}', page.textarea.text)
        reader = self.client.get(page.find('a', string='Open published article')['href'])
        self.assertEqual(reader.status_code, 200)
        self.assertEqual(BeautifulSoup(reader.data, 'html.parser').h1.text, self.guest.title)
        self.assertIn('Jayden Allanach', page.textarea.text)
        with self.store.card(self.slug, write=True) as entries:
            entries[self.pair].status = 'Draft ready'
        self.assertEqual(self.client.get(self.path).status_code, 404)

    def test_changed_guest_quote_uses_headline_and_preview_links_stay_local(self):
        self.owner()
        with self.store.card(self.slug, write=True) as entries:
            entries[self.pair].body = '“private question”'
        self.app.config.update(INTERVIEW_PREVIEW=True, LOCAL_INTERVIEW_SQLITE=True)
        page = BeautifulSoup(self.client.get(self.path).data, 'html.parser')
        self.assertEqual(page.select_one('[data-graphic-text]').text, self.guest.title)
        self.assertIn('Headline', page.select_one('[data-kind]').text)
        self.assertIn(f'http://localhost{self.article}', page.textarea.text)
        self.assertEqual(self.client.get(page.find('a', string='Open published article')['href']).status_code, 200)
        self.app.config['LOCAL_INTERVIEW_SQLITE'] = False
        page = BeautifulSoup(self.client.get(self.path).data, 'html.parser')
        self.assertNotIn('http', page.textarea.text)
        self.assertEqual(page.find('a', string='Open published article')['href'], self.article)

    def test_promoter_gets_their_own_preview_kit(self):
        self.owner()
        first = Interview('Dana One', '', interview_kind='promoter', status='Published',
                          title='A new venue', body='“In our hometown.”', transcript=[('Promoter', 'In our hometown.')])
        second = Interview('Dana Two', '', interview_kind='promoter', status='Published',
                           title='Another perspective', body='Next weekend.')
        with self.store.card(self.slug, write=True) as entries:
            for promoter in [first, second]:
                entries[promoter.fighter, ''] = promoter
        path = f'/interview-desk/{self.slug}/share-kit/{interview_article_key(first)}'
        page = BeautifulSoup(self.client.get(path).data, 'html.parser')
        self.assertIn('Promoter Preview', page.textarea.text)
        self.assertIn('In our hometown.', page.textarea.text)
        self.assertNotIn(second.title, page.get_text())
        desk = BeautifulSoup(self.client.get('/interview-desk?event=' + self.slug).data, 'html.parser')
        self.assertIsNotNone(desk.find('a', href=path))

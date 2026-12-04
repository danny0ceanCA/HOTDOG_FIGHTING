from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bs4 import BeautifulSoup

from app import create_app


class SiteNavigationTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.client = create_app(Path(folder) / 'news.db', discussion_database_url='').test_client()

    def test_shared_pages_and_deep_links_have_internal_destinations(self):
        card = '/regional/events/battle-at-the-hive-5'
        for path, parent in [
            ('/regional', '/'), (card, '/regional/mma'),
            (card + '/stories/first-time-fan', card),
            ('/amateur/events/boxing-692278', '/regional/boxing'),
            ('/unknown', '/'),
        ]:
            with self.subTest(path=path):
                response = self.client.get(path, headers={'Referer': 'https://outside.example/'})
                self.assertEqual(response.status_code, 404 if path == '/unknown' else 200)
                nav = BeautifulSoup(response.data, 'html.parser').select_one('nav.site-nav')
                self.assertEqual([a['href'] for a in nav.select('a')], [
                    parent, '/', '/#mma-news', '/#boxing-news', '/regional',
                ])

    def test_error_page_preserves_method_response_without_third_party_scripts(self):
        response = self.client.post('/')
        self.assertEqual(response.status_code, 405)
        self.assertIn('GET', response.headers['Allow'])
        self.assertNotIn(b'analytics.js', response.data)
        self.assertIn(b'Main navigation', response.data)

    def test_each_regional_sport_link_works_on_first_visit_without_javascript(self):
        index = BeautifulSoup(self.client.get('/regional').data, 'html.parser')
        for link in index.select('.sport-selector a'):
            with self.subTest(path=link['href']):
                fresh = self.client.application.test_client()
                page = BeautifulSoup(fresh.get(link['href']).data, 'html.parser')
                selected = page.select_one('.sport-selector [aria-current="page"]')
                self.assertEqual(selected['href'], link['href'])
                panel = page.find(id=selected['aria-controls'])
                self.assertFalse(panel.has_attr('hidden'))
                for jump in panel.select('.amateur-section-links a'):
                    path, fragment = jump['href'].split('#')
                    self.assertEqual(path, link['href'])
                    self.assertIsNotNone(panel.find(id=fragment))

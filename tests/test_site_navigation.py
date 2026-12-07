from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bs4 import BeautifulSoup

from app import create_app
from regional_polls import matchup_for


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

    def test_public_pages_share_one_theme_and_official_banner_and_keep_their_heading(self):
        card = '/regional/events/battle-at-the-hive-5'
        poll = card + '/picks/' + matchup_for('John Parreira', 'Daniel Stonefield').key
        for path in ['/', '/regional/boxing', card, card + '/stories/first-time-fan',
                     poll, '/regional/friday/2026-12-11', '/unknown']:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404 if path == '/unknown' else 200)
                page = BeautifulSoup(response.data, 'html.parser')
                navigation_script = page.head.select_one('script[src="/static/site_navigation.js"]')
                self.assertEqual(navigation_script.get('blocking'), 'render' if path == '/regional/boxing' else None)
                self.assertIn('public-site', page.body.get('class', []))
                self.assertIsNotNone(page.select_one('link[rel=stylesheet][href="/static/public-site.css"]'))
                [banner] = page.select('header.home-masthead')
                [brand] = banner.select('.home-brand')
                self.assertEqual(brand.get_text(' ', strip=True).casefold(), 'hotdog fighting')
                [frank] = page.select('img[src="/static/flying-frank.png"]')
                self.assertEqual(banner.select_one('.home-frank img'), frank)
                [heading] = page.select('h1')
                if path == '/':
                    self.assertEqual(banner.h1, heading)
                else:
                    self.assertIsNotNone(banner.select_one('a[href="/"][aria-label="Hotdog Fighting home"]'))
                    self.assertEqual(page.main.h1, heading)
                self.assertIsNone(page.select_one('a[href^="/interview-desk"]'))

    def test_error_page_preserves_method_response_without_third_party_scripts(self):
        response = self.client.post('/')
        self.assertEqual(response.status_code, 405)
        self.assertIn('GET', response.headers['Allow'])
        self.assertNotIn(b'analytics.js', response.data)
        self.assertIn(b'Main navigation', response.data)

    def test_each_regional_sport_link_works_on_first_visit_without_javascript(self):
        index = BeautifulSoup(self.client.get('/regional').data, 'html.parser')
        sport_links = index.select('[data-calendar-sport]')
        self.assertEqual([link['href'] for link in sport_links], ['/regional/mma', '/regional/boxing'])
        for link in sport_links:
            with self.subTest(path=link['href']):
                fresh = self.client.application.test_client()
                page = BeautifulSoup(fresh.get(link['href']).data, 'html.parser')
                selected = page.select_one('[data-calendar-sport][aria-current="page"]')
                self.assertEqual(selected['href'], link['href'])
                panel = page.find(id=selected['aria-controls'])
                self.assertFalse(panel.has_attr('hidden'))
                for jump in panel.select('[data-regional-action="jump_section"]'):
                    path, fragment = jump['href'].split('#')
                    self.assertEqual(path, link['href'])
                    self.assertIsNotNone(panel.find(id=fragment))

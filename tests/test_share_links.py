from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from flask import render_template

from app import create_app


class PublicShareLinkTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.app = create_app(Path(folder) / 'news.db', discussion_database_url='')

    def test_preview_and_legacy_pages_offer_public_links_to_the_same_content(self):
        card = '/regional/events/battle-at-the-hive-5'
        article = card + '/stories/first-time-fan'
        preview = self.app.test_client()
        reader = self.app.test_client()
        for path in (card, article):
            with self.subTest(path=path):
                opened = preview.get(path.replace('/regional/', '/amateur/') + '?comments_page=1',
                                     base_url='http://127.0.0.1:8021')
                original = BeautifulSoup(opened.data, 'html.parser')
                control = original.select_one('.share-link')
                link = control.select_one('a[href]')
                self.assertFalse(link.has_attr('hidden'))
                self.assertEqual(link['href'], 'https://hotdogfighting.com' + path)
                self.assertEqual(original.select_one('link[rel=canonical]')['href'], link['href'])
                self.assertEqual(original.select_one('meta[property="og:url"]')['content'], link['href'])
                url = urlsplit(link['href'])
                shared = reader.get(url.path, base_url=f'{url.scheme}://{url.netloc}')
                self.assertEqual(shared.status_code, 200)
                self.assertEqual(BeautifulSoup(shared.data, 'html.parser').h1.text, original.h1.text)

    def test_local_interviews_do_not_offer_an_unpublished_public_link(self):
        self.app.config['INTERVIEW_PREVIEW'] = True
        with self.app.test_request_context('/'):
            for route in ('preview-interviews/0', 'interviews/fighter-and-opponent'):
                markup = render_template('share_link.html', share_label='Copy article link',
                                         share_path='/regional/events/fixture/' + route)
                self.assertIn('Local interview preview', markup)
                self.assertNotIn('https://', markup)

import tempfile
import unittest
from pathlib import Path
from urllib.parse import urldefrag

from bs4 import BeautifulSoup

from app import create_app


EVENT_PATH = '/amateur/events/battle-at-the-hive-5'
INTERVIEW_PATH = EVENT_PATH + '/stories/before-the-bell'


class AmateurInterviewTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.client = create_app(Path(directory.name) / 'test.db').test_client()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser')

    def test_featured_interview_links_to_its_bout_and_back(self):
        amateur = self.page('/amateur')
        feature = amateur.find('a', href=INTERVIEW_PATH)
        self.assertIsNotNone(feature)

        interview = self.page(feature['href'])
        self.assertIn('Before the Bell', interview.h1.get_text(strip=True))
        self.assertIn('sample', interview.main.get_text(' ', strip=True).lower())
        bout_link = interview.find('a', href=EVENT_PATH + '#allanach-harwell')
        self.assertIsNotNone(bout_link)

        event_path, fragment = urldefrag(bout_link['href'])
        event = self.page(event_path)
        editorial = event.select_one('section[aria-labelledby="coverage-heading"]')
        self.assertIsNotNone(editorial.find('a', href=INTERVIEW_PATH))
        bout = event.find(id=fragment)
        self.assertIsNotNone(bout)
        self.assertIn('Jayden Allanach', bout.get_text(' ', strip=True))
        self.assertIn('Ryan Harwell', bout.get_text(' ', strip=True))
        self.assertIsNotNone(bout.find('a', href=INTERVIEW_PATH))

    def test_unknown_story_returns_404(self):
        for path in [EVENT_PATH + '/stories/unknown', '/amateur/events/missing/stories/before-the-bell']:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

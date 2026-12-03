import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from app import create_app


EVENT_PATH = '/amateur/events/battle-at-the-hive-5'
INTERVIEW_PATH = EVENT_PATH + '/stories/before-the-bell'


class AmateurCoverageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.client = create_app(Path(directory.name) / 'test.db').test_client()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser')

    def test_both_sports_show_interviews_then_upcoming_events(self):
        amateur = self.page('/amateur')
        for sport in ('mma', 'boxing'):
            with self.subTest(sport=sport):
                panel = amateur.find(id=f'amateur-{sport}')
                headings = panel.select('.amateur-calendar-columns > section > h2')
                self.assertEqual([heading.get_text(strip=True) for heading in headings],
                                 ['Interviews', 'Upcoming events'])
                self.assertEqual([link['href'] for link in panel.select('.amateur-section-links a')],
                                 [f'#{sport}-interviews', f'#{sport}-upcoming'])
                self.assertIn('No interviews published yet.', panel.get_text(' ', strip=True))

    def test_sample_interview_is_removed_but_bout_card_remains(self):
        self.assertIsNone(self.page('/amateur').find('a', href=INTERVIEW_PATH))
        event = self.page(EVENT_PATH)
        self.assertIsNone(event.find('a', href=INTERVIEW_PATH))
        self.assertEqual(self.client.get(INTERVIEW_PATH).status_code, 404)
        bouts = event.select_one('.amateur-bout-list')
        self.assertIn('Jayden Allanach vs. Ryan Harwell', bouts.get_text(' ', strip=True))
        self.assertIsNotNone(event.find('a', href=EVENT_PATH + '/stories/first-time-fan'))

    def test_unknown_story_returns_404(self):
        for path in [EVENT_PATH + '/stories/unknown', '/amateur/events/missing/stories/before-the-bell']:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

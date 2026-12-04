import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT
from app import create_app


EVENT_PATH = '/regional/events/battle-at-the-hive-5'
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
        amateur = self.page('/regional')
        for sport in ('mma', 'boxing'):
            with self.subTest(sport=sport):
                panel = amateur.find(id=f'amateur-{sport}')
                headings = panel.select('.amateur-calendar-columns > section > h2')
                self.assertEqual([heading.get_text(strip=True) for heading in headings],
                                 ['Interviews & Articles', 'Upcoming events'])
                self.assertEqual([link['href'] for link in panel.select('.amateur-section-links a')],
                                 [f'#{sport}-interviews', f'#{sport}-upcoming'])
        self.assertIsNotNone(amateur.select_one('#amateur-mma .amateur-feature').find(
            'a', href=EVENT_PATH + '/stories/first-time-fan'))
        self.assertIn('No interviews or articles published yet.',
                      amateur.find(id='amateur-boxing').get_text(' ', strip=True))

    def test_regional_navigation_and_legacy_urls(self):
        self.assertEqual([link.get_text(strip=True) for link in self.page('/').find_all('a', href='/regional')],
                         ['Regional', 'Regional'])
        event = self.page('/amateur/events/battle-at-the-hive-5')
        self.assertEqual(event.select_one('[data-share-path]')['data-share-path'], EVENT_PATH)
        story = self.page('/amateur/events/battle-at-the-hive-5/stories/first-time-fan')
        self.assertEqual(story.select_one('[data-share-path]')['data-share-path'],
                         EVENT_PATH + '/stories/first-time-fan')

    def test_event_and_article_pages_share_branding_for_both_sports(self):
        boxing = 'boxing-692278'
        test_story = dict(title='Boxing preview', type='Card preview', body='Preview text.')
        cards = [('mma', 'battle-at-the-hive-5', 'first-time-fan'), ('boxing', boxing, 'preview')]
        with patch.dict(ARTICLES_BY_EVENT, {boxing: {'preview': test_story}}):
            for sport, slug, story in cards:
                card_path = f'/regional/events/{slug}'
                for path in (card_path, f'{card_path}/stories/{story}'):
                    with self.subTest(path=path):
                        page = self.page(path)
                        self.assertIsNotNone(page.select_one('link[href="/static/regional-articles.css"]'))
                        self.assertIsNotNone(page.select_one('.story-masthead a[href="/"]'))
                        self.assertIsNotNone(page.select_one(f'.story-masthead a[href="/regional/{sport}"]'))
                        self.assertIsNotNone(page.select_one('.story-hero h1'))
                        self.assertIsNotNone(page.select_one('.story-hero .story-frank img[src="/static/flying-frank.png"]'))

    def test_guide_uses_its_publication_date_on_story_and_card(self):
        story = self.page(EVENT_PATH + '/stories/first-time-fan')
        listing = self.page(EVENT_PATH)
        for surface in (story.select_one('article'), listing.find(id='first-time-fan')):
            with self.subTest(surface=surface.name):
                date = surface.find('time', datetime='2026-12-03')
                self.assertIsNotNone(date)
                self.assertTrue(date.get_text(strip=True))

    def test_sample_interview_is_removed_but_bout_card_remains(self):
        self.assertIsNone(self.page('/regional').find('a', href=INTERVIEW_PATH))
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

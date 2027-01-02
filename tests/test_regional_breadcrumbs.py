from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import interview_article_key, register_interview_desk
from interview_storage import Interview, InterviewStore
from regional_polls import matchup_for


class RegionalBreadcrumbTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    event_path = '/regional/events/' + slug
    event_title = 'Battle at the Hive 5'

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.app = create_app(Path(folder) / 'news.db', discussion_database_url='')
        self.client = self.app.test_client()

    def assert_trail(self, path, *, parents, current, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status)
        page = BeautifulSoup(response.data, 'html.parser')
        trails = page.select('nav[aria-label="Breadcrumb" i]')
        self.assertEqual(len(trails), 1)
        trail = trails[0]
        items = trail.select('ol > li')
        self.assertEqual([a['href'] for a in trail.select('a[href]')], parents)
        state_link = trail.select_one('a[href^="/regional/states/"]')
        if state_link:
            nav_link = page.select_one('.site-nav a[aria-current="location"]')
            self.assertEqual(nav_link['href'], state_link['href'])
            self.assertEqual(nav_link.get_text(strip=True), state_link.get_text(strip=True))
        self.assertEqual(len(items), len(parents) + 1)
        markers = trail.select('[aria-current="page"]')
        self.assertEqual(len(markers), 1)
        self.assertTrue(markers[0] is items[-1] or markers[0].find_parent('li') is items[-1])
        self.assertFalse(items[-1].find('a', href=True))
        self.assertIn(current, markers[0].get_text(' ', strip=True))

    def test_regional_calendars_and_friday_issue(self):
        self.assert_trail('/regional', parents=['/'], current='Regional')
        for sport, label in [('mma', 'MMA'), ('boxing', 'Boxing')]:
            with self.subTest(sport=sport):
                self.assert_trail('/regional/' + sport, parents=['/', '/regional'], current=label)
        self.assert_trail('/regional/friday/2026-12-11', parents=['/', '/regional'], current='Friday Fight Sheet')

    def test_direct_and_legacy_event_and_story_links_have_canonical_ancestors(self):
        for root in ['/regional', '/amateur']:
            for sport, slug, title in [('mma', self.slug, self.event_title),
                                       ('boxing', 'boxing-692278', 'War in the Bay 2')]:
                with self.subTest(root=root, sport=sport):
                    self.assert_trail(f'{root}/events/{slug}', parents=['/', '/regional', '/regional/states/ca?sport=' + sport],
                                      current=title)
            self.assert_trail(f'{root}/events/{self.slug}/stories/first-time-fan',
                              parents=['/', '/regional', '/regional/states/ca?sport=mma', self.event_path],
                              current='Article')

    def test_poll_and_removed_matchup_keep_link_to_event(self):
        key = matchup_for('John Parreira', 'Daniel Stonefield').key
        path = self.event_path + '/picks/' + key
        parents = ['/', '/regional', '/regional/states/ca?sport=mma', self.event_path]
        self.assert_trail(path, parents=parents, current='John Parreira')
        with patch('regional_poll_routes.cached_amateur_lineup', return_value=[]):
            # Losing the current feed must not erase a matchup with archived results.
            self.assert_trail(path, parents=parents, current='John Parreira')
            without_archive = dict(COVERAGE[self.slug], archived_lineup=[])
            with patch.dict(COVERAGE, {self.slug: without_archive}):
                self.assert_trail(path, parents=parents, current='unavailable', status=404)

        boxing_path = '/regional/events/boxing-692278'
        boxing_bout = dict(number=1, red='Ari Bell', blue='Kai Jones', details='')
        boxing_key = matchup_for(boxing_bout['red'], boxing_bout['blue']).key
        with patch('regional_poll_routes.cached_amateur_lineup', return_value=[boxing_bout]):
            self.assert_trail(boxing_path + '/picks/' + boxing_key,
                              parents=['/', '/regional', '/regional/states/ca?sport=boxing', boxing_path], current='Kai Jones')

    def test_published_fighter_and_promoter_interviews_use_their_event(self):
        store = InterviewStore('', COVERAGE)
        with patch('interview_preview.settings', return_value=('', '')):
            register_interview_desk(self.app, '', 'hash', local_store=store)
        fighter = Interview('Jayden Allanach', 'Ryan Harwell', status='Published',
                            title='The last week of camp', body='An interview.')
        promoter = Interview('Casey Lee', '', interview_kind='promoter', status='Published',
                             title='Inside the next card', body='A promoter preview.')
        with store.card(self.slug, write=True) as entries:
            for item in (fighter, promoter):
                entries[item.fighter, item.opponent] = item
        for item in (fighter, promoter):
            with self.subTest(kind=item.interview_kind):
                self.assert_trail(self.event_path + '/interviews/' + interview_article_key(item),
                                  parents=['/', '/regional', '/regional/states/ca?sport=mma', self.event_path], current='Interview')

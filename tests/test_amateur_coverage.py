import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE
from app import create_app
from regional_editorial import LocalArticles
from regional_features import STATE_FEATURES


EVENT_PATH = '/regional/events/battle-at-the-hive-5'
INTERVIEW_PATH = EVENT_PATH + '/stories/before-the-bell'
TITLE_STORY_PATH = EVENT_PATH + '/stories/thirty-four-seconds-and-a-belt-on-the-line-at-battle-at-the-hive-5'


class AmateurCoverageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.client = create_app(Path(directory.name) / 'test.db').test_client()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser')

    def test_lineup_count_includes_promoter_bouts(self):
        card = dict(COVERAGE['battle-at-the-hive-5'], promoter_bouts=[
            dict(red='First fighter', blue='Second fighter', details='Lightweight'),
            dict(red='Adam Post', blue='Colin Phillips', details='Replaced opponent'),
        ])
        with patch.dict(COVERAGE, {'battle-at-the-hive-5': card}):
            page = self.page(EVENT_PATH)
        listed = page.select('.amateur-bout-list > li, .promoter-bout-list > li')
        self.assertEqual(len(listed), 11)
        self.assertIn('First fighter', page.select_one('.promoter-bout-list').text)
        self.assertNotIn('Adam Post', page.select_one('.promoter-bout-list').text)
        count = page.select_one('.fight-rail #bout-count')
        self.assertEqual(count.get_text(strip=True), f'({len(listed)})')

    def test_both_sports_link_to_coverage_and_upcoming_events(self):
        amateur = self.page('/regional/mma')
        for sport in ('mma', 'boxing'):
            with self.subTest(sport=sport):
                panel = amateur.find(id=f'amateur-{sport}')
                headings = panel.select('h2[id]')
                self.assertEqual([heading.get_text(strip=True) for heading in headings],
                                 ['Latest coverage', 'Upcoming events'])
                sections = [f'{sport}-interviews', f'{sport}-upcoming']
                self.assertEqual([heading['id'] for heading in headings], sections)
                self.assertEqual([link['href'] for link in panel.select('[data-regional-action="jump_section"]')],
                                 [f'/regional/{sport}#{section}' for section in sections])
        mma_story_paths = [link['href'] for link in amateur.select('#amateur-mma .coverage-feed h3 a')]
        self.assertIn(EVENT_PATH + '/stories/first-time-fan', mma_story_paths)
        self.assertLess(mma_story_paths.index(TITLE_STORY_PATH), mma_story_paths.index(EVENT_PATH + '/stories/first-time-fan'))
        boxing_feed = amateur.select_one('[aria-labelledby="boxing-interviews"]')
        self.assertIsNotNone(boxing_feed.find(
            'a', href='/regional/events/boxing-930710/stories/california-silver-gloves-weekend-guide'))

    def test_december_stories_are_listed_by_sport_and_event(self):
        cards = [
            ('mma', 'mma-ssp-mma-l1919', 'three-belts-and-two-unbeatens', '2026-12-07'),
            ('boxing', 'boxing-930710', 'california-silver-gloves-weekend-guide', '2026-12-07'),
            ('mma', 'mma-559-fights-129-l1828', 'seventeen-seconds-for-the-belt', '2026-12-07'),
            ('mma', 'mma-unf-37-mv5sus8m', 'nine-wins-no-losses-one-california-flyweight-title', '2026-12-08'),
            ('mma', 'mma-unf-37-mv5sus8m', 'eleven-seconds-to-make-a-case-for-the-heavyweight-belt', '2026-12-08'),
            ('mma', 'mma-unf-37-mv5sus8m', 'kismetollayev-ramirez-the-first-minute', '2026-12-08'),
            ('boxing', 'boxing-692278', 'the-name-on-the-door-at-stone-boxing', '2026-12-08'),
        ]
        calendar = self.page('/regional/mma')
        for sport, slug, story_key, published_on in cards:
            with self.subTest(sport=sport):
                card_path = f'/regional/events/{slug}'
                story_path = f'{card_path}/stories/{story_key}'
                self.assertIsNotNone(calendar.select_one(f'#amateur-{sport} .coverage-feed').find('a', href=story_path))
                event = self.page(card_path)
                self.assertIsNotNone(event.select_one('[aria-labelledby="coverage-heading"]').find('a', href=story_path))
                story = self.page(story_path)
                self.assertIsNotNone(story.select_one(f'.article-dateline time[datetime="{published_on}"]'))
                self.assertNotIn('Reporting sources', story.article.get_text(' ', strip=True))

    def test_article_sources_are_not_rendered(self):
        event = 'battle-at-the-hive-5'
        slug = 'article-with-sources'
        url = 'https://example.com/reference'
        reader_url = 'https://example.com/official-results'
        article = dict(title='Sourced card preview', type='Card preview', body='Preview text.',
                       published_on='2026-12-06', sources=[('Official reference', url)],
                       reader_links=[('Official results', reader_url)])
        with patch.dict(ARTICLES_BY_EVENT, {event: {slug: article}}):
            story = self.page(f'/regional/events/{event}/stories/{slug}')
        prose = story.select_one('.story-prose')
        self.assertIn('Preview text.', prose.get_text(' ', strip=True))
        self.assertNotIn('Sources', [heading.get_text(strip=True) for heading in prose.select('h2')])
        self.assertIsNone(prose.find('a', href=url))
        self.assertIsNone(prose.find('a', href=reader_url))
        self.assertNotIn('Official results', prose.get_text(' ', strip=True))
        self.assertIsNotNone(story.select_one('.story-event a[href="' + EVENT_PATH + '"]'))

    def test_title_story_is_linked_from_card_and_mma_feed_and_opens_its_bout_poll(self):
        event = self.page(EVENT_PATH)
        self.assertIsNotNone(event.select_one('[aria-labelledby="coverage-heading"]').find('a', href=TITLE_STORY_PATH))
        region = self.page('/regional/mma')
        self.assertIsNotNone(region.select_one('#amateur-mma .coverage-feed').find('a', href=TITLE_STORY_PATH))
        self.assertIsNone(region.select_one('#amateur-boxing .coverage-feed').find('a', href=TITLE_STORY_PATH))
        story = self.page(TITLE_STORY_PATH)
        self.assertIsNotNone(story.select_one('.article-dateline time[datetime="2026-12-06"]'))
        poll_path = story.select_one('.story-prose [data-regional-action="open_poll"]')['href']
        self.assertEqual(self.page(poll_path).h1.get_text(' ', strip=True), 'John Parreira vs. Daniel Stonefield')

        for opponent, expected in [('John Parreira', poll_path), ('New Opponent', None)]:
            lineup = [dict(number=3, red='Daniel Stonefield', blue=opponent, details='170 lbs')]
            with (self.subTest(opponent=opponent),
                  patch.dict(COVERAGE['battle-at-the-hive-5'], lineup_final=False),
                  patch('regional_poll_routes.cached_amateur_lineup', return_value=lineup)):
                link = self.page(TITLE_STORY_PATH).select_one('.story-prose [data-regional-action="open_poll"]')
                self.assertEqual(link['href'] if link else None, expected)

    def test_regional_feed_orders_same_day_stories_by_publish_instant(self):
        day = '2026-12-07'

        def article(title, stamp=None):
            return dict(title=title, type='Report', published_on=day, published_at=stamp)

        slug = 'battle-at-the-hive-5'
        with patch.dict(ARTICLES_BY_EVENT, {slug: {
            'a-latest': article('Latest', '2026-12-07T13:30:00-08:00'),
            'z-earlier': article('Earlier', '2026-12-07T21:00:00+00:00'),
            'date-only': article('Date only'),
        }}):
            page = self.page('/regional/mma')
        links = page.select(f'#amateur-mma .coverage-feed [data-event-slug="{slug}"] h3 a')
        self.assertEqual([link.get_text(strip=True) for link in links], ['Latest', 'Earlier', 'Date only'])

    def test_editorial_revision_keeps_first_publication_timestamp(self):
        store = LocalArticles(self.client.application.config['DB_FILE'])
        slug, key = 'battle-at-the-hive-5', 'new-story'
        store.write(slug, key, dict(title='New story'), create=True, version=0, action='publish')
        first = store.public(slug)[slug][key]
        self.assertTrue(first['published_at'].endswith('+00:00'))
        store.write(slug, key, dict(title='Revised story'), create=False, version=1, action='publish')
        revised = store.public(slug)[slug][key]
        self.assertEqual(revised['published_at'], first['published_at'])
        self.assertEqual(revised['published_on'], first['published_on'])

    def test_regional_feed_collapses_older_stories_for_each_sport(self):
        stories = {
            slug: {
                f'story-{number}': dict(title=f'Story {number}', type='Report',
                                        published_on=f'2026-12-{number:02d}')
                for number in range(1, count + 1)
            }
            for slug, count in [('battle-at-the-hive-5', 8), ('boxing-692278', 6)]
        }
        with patch('app.published_catalog', return_value=stories), patch.dict(STATE_FEATURES, clear=True):
            calendar = self.page('/regional/mma')
        mma = calendar.select_one('#amateur-mma .coverage-feed')
        boxing = calendar.select_one('#amateur-boxing .coverage-feed')
        self.assertEqual([a.get_text(strip=True) for a in mma.select(':scope > article h3 a')],
                         [f'Story {number}' for number in range(8, 2, -1)])
        older = mma.select_one('details.older-articles')
        self.assertFalse(older.has_attr('open'))
        self.assertEqual(older.summary.get_text(strip=True), 'Older articles (2)')
        self.assertEqual([a.get_text(strip=True) for a in older.select('article h3 a')], ['Story 2', 'Story 1'])
        self.assertEqual(len(boxing.select(':scope > article')), 6)
        self.assertIsNone(boxing.select_one('details.older-articles'))

    def test_state_feature_appears_in_regional_feed_and_spotlight(self):
        slug = 'test-california-feature'
        path = f'/regional/features/{slug}'
        story = dict(title='California statewide feature', type='Feature', state='ca', sport='mma',
                     summary='Statewide coverage', body='“A test quote.”', published_on='2026-12-22')
        with patch.dict(STATE_FEATURES, {slug: story}, clear=True):
            feature = self.page(path)
            self.assertEqual(feature.select_one('.story-prose blockquote').text, '“A test quote.”')
            feed = self.page('/regional/mma?state=ca')
            self.assertIsNotNone(feed.select_one(f'#amateur-mma .coverage-feed a[href="{path}"]'))
            self.assertIsNone(feed.select_one(f'#amateur-boxing .coverage-feed a[href="{path}"]'))
            spotlight = self.client.application.extensions['regional_spotlight']
            self.assertTrue(spotlight.save([path], expected=None))
            spotlight = self.page('/regional').select_one('#national-spotlight')
            self.assertEqual(spotlight.select_one('h3 a')['href'], path)
            self.assertEqual([(a.text, a['href']) for a in spotlight.select('.map-story-actions a')],
                             [('Read article', path)])

    def test_regional_navigation_and_legacy_urls(self):
        home_nav = self.page('/').select_one('nav[aria-label="Main navigation"]')
        # Desktop hides the phone-only sport tabs through home.css.
        self.assertEqual([link.get_text(strip=True) for link in home_nav.select('a.home-sport-tab')],
                         ['MMA', 'Boxing'])
        self.assertEqual([link.get_text(strip=True) for link in home_nav.select('a:not([hidden], .home-sport-tab)')],
                         ['Home', 'Regional'])
        self.assertEqual(home_nav.find('a', string='Regional')['href'], '/regional')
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
                        self.assertIsNotNone(page.select_one('.home-masthead a[href="/"]'))
                        self.assertIsNotNone(page.select_one(f'.regional-breadcrumbs a[href="/regional/states/ca?sport={sport}"]'))
                        self.assertIsNotNone(page.select_one('.story-hero h1'))
                        self.assertEqual(len(page.select('img[src="/static/flying-frank.png"]')), 1)

    def test_guide_uses_its_publication_date_on_story_and_card(self):
        story = self.page(EVENT_PATH + '/stories/first-time-fan')
        listing = self.page(EVENT_PATH)
        for surface in (story.select_one('article'), listing.find(id='first-time-fan')):
            with self.subTest(surface=surface.name):
                date = surface.find('time', datetime='2026-12-03')
                self.assertIsNotNone(date)
                self.assertTrue(date.get_text(strip=True))

    def test_sample_interview_is_removed_but_bout_card_remains(self):
        self.assertIsNone(self.page('/regional/mma').find('a', href=INTERVIEW_PATH))
        event = self.page(EVENT_PATH)
        self.assertIsNone(event.find('a', href=INTERVIEW_PATH))
        self.assertEqual(self.client.get(INTERVIEW_PATH).status_code, 404)
        bouts = event.select_one('.amateur-bout-list')
        self.assertIn('Ryan Harwell vs. Jayden Allanach', bouts.get_text(' ', strip=True))
        results = bouts.select('.bout-result')
        self.assertEqual(len(results), 10)
        self.assertEqual(results[-1].get_text(strip=True), 'John Parreira won by TKO · Round 2, 0:45')
        self.assertIsNotNone(event.find('a', href=EVENT_PATH + '/stories/first-time-fan'))

    def test_unknown_story_returns_404(self):
        for path in [EVENT_PATH + '/stories/unknown', '/amateur/events/missing/stories/before-the-bell']:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_unf_preview_is_discoverable_before_first_calendar_import(self):
        event = '/regional/events/mma-unf-37-mv5sus8m'
        story = event + '/stories/sanchez-farnsworth-fifteen-pounds-and-a-state-title'
        for path, region in [(event, '[aria-labelledby="coverage-heading"]'), ('/regional/mma', '#amateur-mma .coverage-feed')]:
            with self.subTest(path=path):
                self.assertIsNotNone(self.page(path).select_one(region).find('a', href=story))
        article = self.page(story)
        self.assertIn('UNF 37', article.h1.get_text(strip=True))
        self.assertIsNotNone(article.select_one('.article-dateline time[datetime="2026-12-06"]'))

    def test_promoter_announcements_and_archived_camo_lineup_show_on_event_pages(self):
        for slug, matchup in [
            ('mma-unf-37-mv5sus8m', 'Sergio Perez vs. Patrick Becker'),
            ('mma-fxc-mma-mw5k3ndt', 'Ernie Juarez vs. Tsvetomir Todorov'),
        ]:
            page = self.page(f'/regional/events/{slug}')
            row = page.select_one('.promoter-bout-list li')
            for name in matchup.split(' vs. '):
                self.assertIn(name, row.select_one('.bout-fighters').get_text(' ', strip=True))
            self.assertEqual(len(row.select('a')), 1)
            self.assertIsNotNone(row.select_one('a.fight-row'))
            announcement = COVERAGE[slug]['promoter_bouts'][0]['url']
            self.assertIsNotNone(page.select_one(f'.lineup-source[href="{announcement}"]'))
            self.assertIsNone(row.find('form'))
        archive = self.page('/regional/events/mma-559-fights-129-l1828')
        self.assertEqual(archive.select_one('#bout-card-heading').text, 'Bout Results')
        self.assertEqual(len(archive.select('.amateur-bout-list li')), 5)
        self.assertEqual(len(archive.select('.promoter-bout-list li')), 9)
        self.assertEqual(len(archive.find_all('strong', string='Listed as canceled by Tapology')), 2)
        self.assertIsNotNone(archive.find('a', string=lambda label: label and 'Tapology listing' in label))
        reordered = [dict(number=1, red='Jacob Hernandez', blue='Nathan Goodman', details='185 lbs')]
        with patch('regional_discussion.cached_amateur_lineup', return_value=reordered):
            page = self.page('/regional/events/mma-559-fights-129-l1828')
        self.assertEqual(page.select_one('.amateur-bout-list .bout-result').get_text(strip=True),
                         'Nathan Goodman won by split decision')

    def test_event_coverage_and_lineup_precede_the_full_width_community_board(self):
        for path in (EVENT_PATH, '/regional/events/boxing-692278'):
            with self.subTest(path=path):
                page = self.page(path)
                sections = ['coverage-heading', 'bout-card-heading', 'discussion']
                self.assertIsNone(page.select_one('.event-section-nav'))
                self.assertEqual([target['id'] for target in page.find_all(id=sections)], sections)
                grid = page.select_one('.amateur-coverage-grid')
                self.assertEqual(grid.find_previous_sibling().name, 'header')
                self.assertIsNotNone(grid.find(id='coverage-heading'))
                self.assertIsNotNone(grid.find(id='bout-card-heading'))
                board = grid.find_next_sibling(id='discussion')
                self.assertIsNotNone(board)
                self.assertIsNotNone(board.find('form'))
                lineup = page.select('.amateur-bout-list li')
                region = page.select_one('.lineup-scroll[tabindex="0"]')
                if path == EVENT_PATH:
                    self.assertGreater(len(lineup), 4)
                    self.assertEqual(region['aria-label'], f'All {len(lineup)} bouts')
                    self.assertIsNotNone(region.find(id=lineup[-1]['id']))
                else:
                    self.assertIsNone(region)

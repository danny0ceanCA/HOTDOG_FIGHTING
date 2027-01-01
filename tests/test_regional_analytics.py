import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from flask import render_template_string

from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE
from app import create_app
from interview_preview import interview_article_key, register_interview_desk
from interview_storage import Interview, InterviewStore
from regional_sources import REGIONAL_STATES


class RegionalAnalyticsMarkupTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    event_path = '/regional/events/' + slug
    title_preview = 'thirty-four-seconds-and-a-belt-on-the-line-at-battle-at-the-hive-5'

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.app = create_app(Path(folder) / 'news.db', discussion_database_url='')
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('', '')):
            register_interview_desk(self.app, '', 'test-owner-hash')
        self.client = self.app.test_client()

    def page(self, path, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status)
        return BeautifulSoup(response.data, 'html.parser')

    def test_calendar_legacy_and_sport_links_identify_the_visible_calendar(self):
        for path, sport in [('/regional/mma', 'mma'), ('/amateur/mma', 'mma'), ('/regional/boxing', 'boxing')]:
            with self.subTest(path=path):
                page = self.page(path)
                self.assertEqual(len(page.select('script[src*="/analytics.js"]')), 1)
                self.assertEqual(json.loads(page.select_one('meta[name="hf-regional-states"]')['content']), REGIONAL_STATES)
                self.assertIsNotNone(page.select_one('.home-masthead[data-regional-section="masthead"] a[data-destination="home"][data-regional-action="site_navigation"]'))
                main = page.select_one('main[data-regional-page="calendar"]')
                self.assertEqual(main['data-sport'], sport)
                visible = main.select_one(f'#amateur-{sport}:not([hidden])')
                link = visible.select_one('.regional-card [data-regional-action="open_event"]')
                card = link.find_parent(class_='regional-card')
                self.assertEqual(link['href'], '/regional/events/' + card['data-event-slug'])
                self.assertIsNotNone(card.select_one('[data-regional-action="official_card"]'))
                self.assertEqual({a['data-destination'] for a in page.select('.site-nav [data-regional-action]')},
                                 {'back', 'fight_news', 'fight_map'})

    def test_event_and_coverage_share_the_same_public_identifiers(self):
        pair = ('Jayden Allanach', 'Ryan Harwell')
        interview = Interview(*pair, status='Published', title='Post-camp interview', body='Interview body')
        with self.store.card(self.slug, write=True) as items:
            items[pair] = interview
        interview_id = interview_article_key(interview).rsplit('-', 1)[-1]
        report_path = self.event_path + '/interviews/id/' + interview_id
        canonical_path = self.event_path + '/interviews/' + interview_article_key(interview)
        report_link = self.client.get(report_path)
        self.assertEqual(report_link.status_code, 302)
        self.assertEqual(report_link.location, canonical_path)
        event = self.page(self.event_path)
        main = event.select_one('main[data-regional-page="event"]')
        self.assertEqual((main['data-event-slug'], main['data-sport']), (self.slug, 'mma'))
        calendar = self.page('/regional/mma')
        public_ids = [('interview', interview_id), ('article', self.title_preview), ('article', 'first-time-fan')]
        for page_type, story_id in public_ids:
            for page in [calendar, event]:
                with self.subTest(story=story_id, page=page.main['data-regional-page']):
                    card = page.select_one(f'article[data-story-slug="{story_id}"]')
                    self.assertIsNotNone(card)
                    link = card.select_one(f'[data-regional-action="open_{page_type}"]')
                    self.assertIsNotNone(link)
                    self.assertEqual((card['data-event-slug'], card['data-story-slug']), (self.slug, story_id))
                    detail = self.page(link['href'])
                    self.assertIsNotNone(detail.select_one('script[src*="/analytics.js"]'))
                    context = detail.select_one(f'main[data-regional-page="{page_type}"]')
                    self.assertEqual((context['data-event-slug'], context['data-story-slug'], context['data-sport']),
                                     (self.slug, story_id, 'mma'))
                    self.assertIsNotNone(context.select_one('#discussion form'))
        with self.store.card(self.slug, write=True) as items:
            items[pair].status = 'Draft ready'
        self.assertEqual(self.client.get(report_path).status_code, 404)

    def test_feed_orders_published_coverage_across_cards_and_links_directly_to_each_story(self):
        # This test supplies its own event stories. Isolate it from unrelated statewide features.
        self.enterContext(patch('app.state_feature_stories', return_value=[]))
        second = 'mma-ringside-night'
        boxing = 'boxing-692278'
        self.enterContext(patch.dict(COVERAGE, {second: {
            'title': 'Ringside Night', 'sport': 'Amateur MMA', 'date': '2026-11-28',
            'venue': 'Sacramento', 'official_url': 'https://example.org/ringside-night',
        }}))
        self.enterContext(patch.dict(ARTICLES_BY_EVENT, {
            self.slug: {key: ARTICLES_BY_EVENT[self.slug][key] for key in (self.title_preview, 'first-time-fan')},
            boxing: {'ringside': {
                'title': 'From the boxing ring', 'type': 'Report', 'body': 'From ringside.',
                'published_on': '2026-12-06',
            }},
        }, clear=True))
        fighter = Interview('Jayden Allanach', 'Ryan Harwell', status='Published', title='Inside camp',
                            body='We train at home.', published_at='2026-12-02T22:00:00+00:00')
        promoter = Interview('Alex', '', status='Published', interview_kind='promoter', title='Meet the promoter',
                             body='Our club is hosting.', published_at='2026-12-04T22:00:00+00:00')
        private = Interview('Blair', '', status='Draft ready', title='Unpublished preview')
        for slug, item in [(self.slug, fighter), (second, promoter), (second, private)]:
            with self.store.card(slug, write=True) as items:
                items[item.fighter, item.opponent] = item

        calendar = self.page('/regional/mma')
        cards = calendar.select('#amateur-mma .regional-story-card')
        expected = [
            (self.slug, 'stories/' + self.title_preview, ARTICLES_BY_EVENT[self.slug][self.title_preview]['title'],
             '2026-12-06'),
            (second, 'interviews/' + interview_article_key(promoter), promoter.title, '2026-12-04'),
            (self.slug, 'stories/first-time-fan', ARTICLES_BY_EVENT[self.slug]['first-time-fan']['title'],
             '2026-12-03'),
            (self.slug, 'interviews/' + interview_article_key(fighter), fighter.title, '2026-12-02'),
        ]
        self.assertEqual(len(cards), len(expected))
        for card, (slug, suffix, title, day) in zip(cards, expected):
            with self.subTest(title=title):
                event_path = '/regional/events/' + slug
                story_path = event_path + '/' + suffix
                headline = card.select_one('h3 a')
                self.assertEqual((headline.get_text(strip=True), headline['href']), (title, story_path))
                self.assertTrue(any(a.get_text(' ', strip=True).startswith('Read ')
                                    for a in card.find_all('a', href=story_path)))
                self.assertEqual(card.select_one('time')['datetime'], day)
                self.assertEqual(card.select_one('[data-share-path]')['data-share-path'], story_path)
                event_link = card.select_one('[data-regional-action="open_event"]')
                self.assertEqual(event_link['href'], event_path)
                self.assertIn('Event page', event_link.parent.get_text(' ', strip=True))
                self.assertEqual(self.page(story_path).h1.get_text(strip=True), title)
        self.assertEqual([a['href'] for a in calendar.select('#amateur-boxing .regional-story-card h3 a')],
                         [f'/regional/events/{boxing}/stories/ringside'])

    def test_private_invites_desk_errors_and_local_previews_omit_analytics(self):
        pair = ('Jayden Allanach', 'Ryan Harwell')
        invite = Interview(*pair, status='Invited')
        with self.store.card(self.slug, write=True) as items:
            items[pair] = invite
        with self.app.test_request_context('/'):
            invite_path = render_template_string('{{ interview_invite_url(slug, 0, item) }}', slug=self.slug, item=invite)
        for path, status in [('/interview-desk/login', 200), (invite_path, 200), ('/regional/events/missing', 404)]:
            with self.subTest(path=path):
                page = self.page(path, status)
                self.assertFalse(page.select('script[src*="analytics"], script[src^="http"], [data-regional-page]'))
                [banner] = page.select('.home-masthead')
                self.assertIsNotNone(banner.select_one('.home-brand[href="/"]'))
                [frank] = page.select('img[src="/static/flying-frank.png"]')
                self.assertEqual(banner.select_one('.home-frank img'), frank)
                self.assertEqual(page.select('h1'), [page.main.h1])
        self.app.config['INTERVIEW_PREVIEW'] = True
        self.assertFalse(self.page(self.event_path).select('script[src*="analytics"]'))

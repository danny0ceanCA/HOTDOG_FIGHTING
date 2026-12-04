from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from flask import render_template_string

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import interview_article_key, register_interview_desk
from interview_storage import Interview, InterviewStore


class RegionalAnalyticsMarkupTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    event_path = '/regional/events/' + slug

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
        for path, sport in [('/regional', 'mma'), ('/amateur/mma', 'mma'), ('/regional/boxing', 'boxing')]:
            with self.subTest(path=path):
                page = self.page(path)
                self.assertEqual(len(page.select('script[src*="/analytics.js"]')), 1)
                main = page.select_one('main[data-regional-page="calendar"]')
                self.assertEqual(main['data-sport'], sport)
                visible = main.select_one(f'#amateur-{sport}:not([hidden])')
                link = visible.select_one('.regional-card [data-regional-action="open_event"]')
                card = link.find_parent(class_='regional-card')
                self.assertEqual(link['href'], '/regional/events/' + card['data-event-slug'])
                self.assertIsNotNone(card.select_one('[data-regional-action="official_card"]'))
                self.assertEqual({a['data-destination'] for a in page.select('.site-nav [data-regional-action]')},
                                 {'back', 'home', 'mma', 'boxing', 'regional'})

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
        calendar = self.page('/regional')
        for page_type, story_id in [('interview', interview_id), ('article', 'first-time-fan')]:
            for page in [calendar, event]:
                with self.subTest(page_type=page_type, page=page.main['data-regional-page']):
                    link = page.select_one(f'[data-regional-action="open_{page_type}"]')
                    card = link.find_parent('article')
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
                self.assertFalse(page.select('script[src*="analytics"], [data-regional-page]'))
        self.app.config['INTERVIEW_PREVIEW'] = True
        self.assertFalse(self.page(self.event_path).select('script[src*="analytics"]'))

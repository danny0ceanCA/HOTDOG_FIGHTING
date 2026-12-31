from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT
from interview_preview import create_preview_app, DEMO_PASSCODE


DESK = '/interview-desk/spotlight'
EVENT = 'battle-at-the-hive-5'
STORIES = [f'/regional/events/{EVENT}/stories/spotlight-{key}' for key in ('one', 'two', 'three')]


class RegionalSpotlightTests(unittest.TestCase):
    def setUp(self):
        self.db_file = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.enterContext(patch.dict(ARTICLES_BY_EVENT, {EVENT: {
            path.rsplit('/', 1)[1]: dict(title=f'Feature {index}', type='Feature',
                                       published_on='2026-12-06')
            for index, path in enumerate(STORIES, start=1)
        }}))
        self.app = create_preview_app(self.db_file, database_url='')
        self.owner = self.app.test_client()
        login = self.owner.get(DESK).location
        self.assertTrue(login.endswith('?next=spotlight'))
        result = self.owner.post(login, data={'csrf': self.token(login), 'passcode': DEMO_PASSCODE})
        self.assertEqual(result.location, DESK)

    def token(self, path):
        page = BeautifulSoup(self.owner.get(path).data, 'html.parser')
        return page.select_one('[name=csrf]')['value']

    def featured(self, client):
        page = BeautifulSoup(client.get('/regional').data, 'html.parser')
        return [link['href'] for link in page.select('#national-spotlight h3 a')]

    def desk_fields(self):
        page = BeautifulSoup(self.owner.get(DESK).data, 'html.parser')
        return {name: page.select_one(f'.desk-spotlight-form [name={name}]')['value']
                for name in ('csrf', 'selection')}

    def save(self, **fields):
        defaults = dict(story_1='', story_2='', story_3='', **self.desk_fields())
        return self.owner.post(DESK, data={**defaults, **fields})

    def test_saves_order_across_restarts_and_clears(self):
        self.assertEqual(self.featured(self.app.test_client()), [])
        self.assertEqual(self.save(story_1=STORIES[2], story_2=STORIES[0], story_3=STORIES[1]).status_code, 303)
        reader = create_preview_app(self.db_file, database_url='').test_client()
        self.assertEqual(self.featured(reader), [STORIES[2], STORIES[0], STORIES[1]])
        for path in self.featured(reader):
            self.assertEqual(reader.get(path).status_code, 200)
        self.assertEqual(self.save().status_code, 303)
        self.assertEqual(self.featured(reader), [])

    def test_spotlight_links_to_the_full_article_and_the_event_separately(self):
        self.assertEqual(self.save(story_1=STORIES[0]).status_code, 303)
        page = BeautifulSoup(self.owner.get('/regional').data, 'html.parser')
        story = page.select_one('.atlas-spotlight-story')
        actions = story.select('.map-story-actions a')
        self.assertEqual([(a.text, a['href'], a['data-regional-action']) for a in actions], [
            ('Read article', STORIES[0], 'open_article'),
            ('View event page', f'/regional/events/{EVENT}', 'open_event'),
        ])
        self.assertEqual(story.select_one('h3 a')['href'], actions[0]['href'])
        for link, destination in zip(actions, ('article', 'event')):
            opened = BeautifulSoup(self.owner.get(link['href']).data, 'html.parser')
            self.assertEqual(opened.main['data-regional-page'], destination)

    def test_rejects_invalid_selections_and_hides_withdrawn_stories(self):
        self.assertEqual(self.owner.post(DESK, data={'story_1': STORIES[0]}).status_code, 400)
        self.assertEqual(self.save(story_1='/unpublished').status_code, 422)
        self.assertEqual(self.save(story_1=STORIES[0], story_2=STORIES[0]).status_code, 422)
        self.assertEqual(self.save(story_1=STORIES[0], story_2=STORIES[1]).status_code, 303)
        key = STORIES[0].rsplit('/', 1)[1]
        self.app.extensions['local_articles'].write(EVENT, key, {}, create=False, version=0, action='withdraw')
        self.assertEqual(self.featured(self.app.test_client()), [STORIES[1]])

    def test_stale_tab_cannot_overwrite_a_new_selection(self):
        stale = self.desk_fields()
        self.assertEqual(self.save(story_1=STORIES[1]).status_code, 303)
        result = self.owner.post(DESK, data=dict(stale, story_1='', story_2='', story_3=''))
        self.assertEqual(result.status_code, 409)
        self.assertEqual(self.featured(self.app.test_client()), [STORIES[1]])

        spotlight = self.app.extensions['regional_spotlight']
        self.assertTrue(spotlight.save([STORIES[2]], expected=[STORIES[1]]))
        self.assertFalse(spotlight.save([], expected=[STORIES[1]]))
        self.assertEqual(spotlight.selection(), [STORIES[2]])

    def test_partial_submission_does_not_clear_or_replace_picks(self):
        self.assertEqual(self.save(story_1=STORIES[0], story_2=STORIES[1]).status_code, 303)
        result = self.owner.post(DESK, data=dict(self.desk_fields(), story_1=STORIES[2]))
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.featured(self.app.test_client()), STORIES[:2])

    def test_interview_catalog_outage_keeps_articles_and_protects_saved_interviews(self):
        interview = f'/regional/events/{EVENT}/interviews/feature-interview'
        spotlight = self.app.extensions['regional_spotlight']
        self.assertTrue(spotlight.save([interview, STORIES[0]], expected=None))
        with patch.dict(self.app.extensions, {
            'regional_interview_feed': lambda: self.fail_interview_catalog()
        }):
            self.assertEqual(self.featured(self.app.test_client()), [STORIES[0]])
            self.assertEqual(self.owner.get(DESK).status_code, 200)
            self.assertEqual(self.save(story_1=STORIES[1]).status_code, 503)
            self.assertEqual(spotlight.selection(), [interview, STORIES[0]])
            self.assertTrue(spotlight.save([STORIES[0]], expected=[interview, STORIES[0]]))
            self.assertEqual(self.save(story_1=STORIES[1]).status_code, 303)

    @staticmethod
    def fail_interview_catalog():
        raise sqlite3.OperationalError('Interview catalog unavailable')

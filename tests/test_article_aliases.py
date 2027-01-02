from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from app import create_app
from regional_editorial import alias_story_key, public_articles, published_catalog


PRIMARY = 'registry-2fe0ed49-ad0b-400f-b743-845724236346'
ALIAS = 'registry-fcbcdc07-53d3-4dbe-b9af-3a98e9b8298e'
SECOND = 'tx-commission-mma-21181ce6c42e39c260'
PREVIEW = 'regional-card-preview'
EVENT = f'/regional/events/{PRIMARY}'
OLD = f'/regional/events/{ALIAS}/stories/{PREVIEW}'


def story(name):
    return dict(title=name, summary='Summary', body='Report on ' + name,
                published_on='2026-12-30', type='Card preview')


class ArticleAliasTests(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.app = create_app(root / 'news.db', discussion_database_url='')
        self.client = self.app.test_client()
        self.enterContext(patch('regional_editorial.ARTICLES_BY_EVENT', {PRIMARY: {'profile': story('Profile')}}))
        card = dict(name='Fury Fighting Championship 128', date='2027-01-24', state='tx',
                    venue='Imagen Venues, Houston, TX', source='Combat Registry', url='https://example.org/card')
        cards = {slug: ('mma', card) for slug in (PRIMARY, ALIAS, SECOND)}
        self.stories = {PRIMARY: {PREVIEW: story('Main event')}, ALIAS: {PREVIEW: story('Opening bouts')}}
        self.app.extensions['nationwide'] = Mock(
            cards=Mock(return_value=cards), card=Mock(side_effect=cards.get),
            articles=Mock(return_value=self.stories), lineups=Mock(return_value={}),
            lineup=Mock(return_value=None), lineup_checks=Mock(return_value={}))

    def test_same_key_preserves_each_story_from_catalog_through_legacy_link(self):
        with self.app.test_request_context():
            catalog = published_catalog()
            self.assertNotIn(ALIAS, catalog)
            stories = catalog[PRIMARY]
            self.assertEqual(stories, public_articles(PRIMARY))
            key = alias_story_key(ALIAS, PREVIEW)
            self.assertEqual(len(stories), 3)
            self.assertIn('profile', stories)
            self.assertNotEqual(key, PREVIEW)
            self.assertEqual(stories[key]['title'], 'Opening bouts')
            self.assertEqual(stories[PREVIEW]['title'], 'Main event')
        old_target = f'{EVENT}/stories/{key}'
        for path in (OLD, OLD.replace('/regional/', '/amateur/')):
            for method in (self.client.get, self.client.head):
                result = method(path)
                self.assertEqual((result.status_code, result.location), (301, old_target))
        self.assertEqual(self.client.get(OLD + '-missing').status_code, 404)
        self.assertIn(b'Report on Opening bouts', self.client.get(old_target).data)
        self.assertIn(b'Report on Main event', self.client.get(f'{EVENT}/stories/{PREVIEW}').data)
        for page in (EVENT, '/regional/mma?state=tx'):
            content = self.client.get(page).data
            self.assertIn(old_target.encode(), content)
            self.assertIn(f'{EVENT}/stories/{PREVIEW}'.encode(), content)
            self.assertNotIn(OLD.encode(), content)
        self.stories[ALIAS][PREVIEW]['title'] = 'New headline'
        self.assertEqual(self.client.get(OLD).location, old_target)

    def test_identical_copies_and_multiple_aliases_do_not_overwrite_existing_keys(self):
        with self.app.test_request_context():
            generated = alias_story_key(ALIAS, PREVIEW)
        self.stories[PRIMARY][generated] = story('Other story using that suffix')
        self.stories[SECOND] = {PREVIEW: story('Third preview'), 'feature': story('Feature')}
        self.stories[ALIAS]['feature'] = story('Feature')
        with self.app.test_request_context():
            stories = public_articles(PRIMARY)
            self.assertEqual(stories, published_catalog()[PRIMARY])
            self.assertEqual(len(stories), 6)
            self.assertEqual(stories[generated]['title'], 'Other story using that suffix')
            self.assertEqual(stories[alias_story_key(ALIAS, PREVIEW)]['title'], 'Opening bouts')
            self.assertEqual(stories[alias_story_key(SECOND, PREVIEW)]['title'], 'Third preview')
            self.assertEqual(alias_story_key(SECOND, 'feature'), 'feature')

    def test_moved_story_keeps_its_own_comments_and_form(self):
        store = self.app.extensions['regional_discussions']
        store.submit(ALIAS, 'Reader', 'Original discussion', 'visitor', 'post', thread_key='story:' + PREVIEW)
        target = self.client.get(OLD).location
        page = self.client.get(target)
        self.assertIn(b'Original discussion', page.data)
        self.assertNotIn(b'Original discussion', self.client.get(f'{EVENT}/stories/{PREVIEW}').data)
        token = BeautifulSoup(page.data, 'html.parser').select_one('#discussion [name=csrf]')['value']
        response = self.client.post(OLD + '/comments', data=dict(csrf=token, display_name='Reader', body='Another post'),
                                    follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Another post', response.data)
        self.assertEqual(len(store.approved(ALIAS, thread_key='story:' + PREVIEW)), 2)

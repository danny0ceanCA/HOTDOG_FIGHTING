from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT
from app import create_app
from regional_editorial import without_sources
from regional_features import STATE_FEATURES


class ReaderSourcesTests(unittest.TestCase):
    def test_source_blocks_are_removed_without_cutting_following_sections(self):
        for heading in ('## Sources', '### REPORTING SOURCES:', '**Sources:**', 'References', '## Source notes ##',
                        'Source: Commission', '## Citations', '__Sources & links__'):
            with self.subTest(heading=heading):
                text = f'First round.\r\n\r\n---\r\n{heading}\r\n- Link\r\n\r\n## Next round\n\n“Good fight.”'
                self.assertEqual(without_sources(text), 'First round.\n\n## Next round\n\n“Good fight.”')
        text = '## Sources of strength\n\nSources confirmed the rematch.\n\n“Sources? My coach.”'
        self.assertEqual(without_sources(text + '\n## Sources\n\n### Records\n\nLink'), text)

    def test_private_source_material_stays_out_of_public_pages_and_share_descriptions(self):
        db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        app = create_app(db, discussion_database_url='')
        client = app.test_client()
        event = 'battle-at-the-hive-5'
        path = f'/regional/events/{event}/stories/test-report'
        article = dict(title='An opening-round win', type='Report', published_on='2026-12-06',
                       summary='The finish.\n\nSource: Private note',
                       body='Inside the bout.\n\n## Sources\n\nPrivate note\n\nhttps://evidence.example/1',
                       sources=[('Private note', 'https://evidence.example/1')])
        self.enterContext(patch.dict(ARTICLES_BY_EVENT, {event: {'test-report': article}}))
        self.enterContext(patch.dict(STATE_FEATURES, {'test-feature': dict(article, state='ca', sport='mma')}))
        app.extensions['regional_spotlight'].save([path], None)
        for url in (path, '/regional/features/test-feature', '/regional', '/regional/states/ca', '/regional/mma'):
            with self.subTest(url=url):
                response = client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'The finish.', response.data)
                self.assertNotIn(b'Private note', response.data)
                self.assertNotIn(b'evidence.example', response.data)
                if url in (path, '/regional/features/test-feature'):
                    page = BeautifulSoup(response.data, 'html.parser')
                    self.assertEqual(page.select_one('.story-prose').get_text(' ', strip=True),
                                     'The finish. Inside the bout.')
                    self.assertEqual(page.select_one('[property="og:description"]')['content'], 'The finish.')
        self.assertIn('## Sources', article['body'])
        self.assertIn('Private note', article['summary'])
        self.assertEqual(article['sources'][0][0], 'Private note')

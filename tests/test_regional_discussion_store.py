from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from regional_discussion_store import COMMENTS_PER_WINDOW, WINDOW_SECONDS, DiscussionStore


class DiscussionStoreTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db_file = Path(directory.name) / 'news.db'
        self.store = DiscussionStore(self.db_file)

    def test_posts_are_visible_on_their_own_thread_and_removals_survive_restart(self):
        self.store.submit('mma-card', 'Fan', 'My first show.', 'a', 'event')
        self.store.submit('mma-card', 'Fan', 'Great read.', 'a', 'feature',
                          thread_key='story:preview', thread_title='Fight preview')
        self.store.submit('mma-card', 'Fan', 'Great interview.', 'a', 'interview',
                          thread_key='interview:1', thread_title='Talking to the champ')
        self.store.submit('boxing-card', 'Fan', 'Great atmosphere.', 'b', 'event',
                          thread_key='story:preview', thread_title='Boxing preview')
        boxing, interview, feature, mma = self.store.recent()
        self.assertEqual(self.store.approved('mma-card'), [mma])
        self.assertEqual(self.store.approved('mma-card', thread_key='interview:1'), [interview])
        self.assertEqual(self.store.approved('mma-card', thread_key='story:preview'), [feature])
        self.assertEqual(self.store.approved('boxing-card', thread_key='story:preview'), [boxing])
        self.assertEqual(feature.thread_title, 'Fight preview')
        self.assertEqual(self.store.recent(limit=2, offset=1), [interview, feature])
        self.assertEqual(self.store.pending(), [])
        self.assertTrue(self.store.remove(feature.id))
        self.assertFalse(self.store.remove(feature.id))

        reopened = DiscussionStore(self.db_file)
        self.assertFalse(reopened.moderate(feature.id, 'approve'))
        self.assertEqual(reopened.approved('mma-card', thread_key='story:preview'), [])
        self.assertEqual(reopened.recent(), [boxing, interview, mma])
        self.assertEqual(reopened.submit('mma-card', 'Fan', 'Great read.', 'a', 'feature',
                                         thread_key='story:preview', thread_title='Fight preview'), 'duplicate')
        self.assertEqual(reopened.submit('mma-card', 'Fan', 'Another', 'a', 'new'), 'rate_limited')

    def test_legacy_comments_keep_their_scope_and_review_status_after_upgrade(self):
        with closing(sqlite3.connect(self.db_file)) as conn, conn:
            conn.execute('''CREATE TABLE regional_comments (
                id INTEGER PRIMARY KEY, event_slug TEXT NOT NULL, display_name TEXT NOT NULL,
                body TEXT NOT NULL, created_at BIGINT NOT NULL, author_key TEXT NOT NULL,
                submission_key TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                UNIQUE (author_key, submission_key))''')
            conn.executemany('''INSERT INTO regional_comments VALUES (
                ?, 'event', 'Fan', 'Legacy', 10, 'a', ?, ?)''',
                [(1, '1', 'approved'), (2, '2', 'pending'), (3, '3', 'dismissed'), (4, '4', 'pending')])
        self.assertEqual([c.id for c in self.store.approved('event')], [1])
        self.assertEqual(self.store.approved('event', thread_key='story:preview'), [])
        self.assertEqual([c.id for c in self.store.pending()], [2, 4])
        self.assertTrue(self.store.moderate(2, 'approve'))
        self.assertTrue(self.store.moderate(4, 'dismiss'))
        self.assertFalse(self.store.moderate(3, 'approve'))
        self.assertTrue(self.store.remove(1))
        self.assertEqual(self.store.submit('event', 'Fan', 'New post', 'b', '1'), 'submitted')
        reopened = DiscussionStore(self.db_file)
        self.assertEqual([c.id for c in reopened.recent()], [5, 2])
        self.assertEqual(reopened.approved('event'), reopened.recent())
        self.assertEqual(reopened.pending(), [])
        self.assertTrue(all(c.thread_key == c.thread_title == '' for c in reopened.recent()))

    def test_quota_and_retry_serialized_across_workers(self):
        def post(token):
            return DiscussionStore(self.db_file).submit('card-' + token, 'Fan', 'Go!', 'a', token)

        with patch('regional_discussion_store.time', return_value=10000):
            with ThreadPoolExecutor(max_workers=5) as workers:
                statuses = list(workers.map(post, ['1'] * 5))
                self.assertEqual(statuses.count('submitted'), 1)
                self.assertEqual(statuses.count('duplicate'), 4)
                statuses = list(workers.map(post, [str(i) for i in range(2, 7)]))
            self.assertEqual(statuses.count('submitted'), COMMENTS_PER_WINDOW - 1)
            self.assertEqual(statuses.count('rate_limited'), len(statuses) - COMMENTS_PER_WINDOW + 1)
            self.assertEqual(post('1'), 'duplicate')
            self.assertEqual(len(self.store.recent()), COMMENTS_PER_WINDOW)
        with patch('regional_discussion_store.time', return_value=10000 + WINDOW_SECONDS):
            self.assertEqual(post('new'), 'submitted')

    def test_storage_configuration_does_not_connect_until_used(self):
        with patch('regional_discussion_store.psycopg.connect', side_effect=AssertionError('eager connection')):
            DiscussionStore(self.db_file, 'postgresql://unused')
        self.assertFalse(self.db_file.exists())

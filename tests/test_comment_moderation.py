from pathlib import Path
from contextlib import closing
import hashlib
import os
import sqlite3
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import create_preview_app, DEMO_PASSCODE, enable_production_interview_desk, interview_article_key
from interview_storage import Interview, InterviewStore
from regional_discussion import MONDAY_FINISH_SLUG, interview_thread_key


class CommentModerationTests(unittest.TestCase):
    queue = '/interview-desk/comments'
    login = '/interview-desk/login'

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = create_preview_app(Path(folder.name) / 'news.db', database_url='')
        self.store = app.extensions['regional_discussions']
        self.owner = app.test_client()
        self.guest = app.test_client()

    def csrf(self, client, path):
        page = BeautifulSoup(client.get(path).data, 'html.parser')
        return page.select_one('input[name=csrf]')['value']

    def sign_in(self):
        return self.owner.post(self.login, follow_redirects=True,
                               data={'csrf': self.csrf(self.owner, self.login), 'passcode': DEMO_PASSCODE})

    def test_new_desk_links_to_empty_moderation_page(self):
        desk = BeautifulSoup(self.sign_in().data, 'html.parser')
        path = desk.find('a', string='Manage Regional comments')['href']
        page = self.owner.get(path)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'No Regional comments have been published yet.', page.data)
        self.assertNotIn(b'Review previously submitted comments', page.data)

    def test_only_owner_can_remove_a_published_comment(self):
        mma, boxing = 'battle-at-the-hive-5', 'boxing-692278'
        self.store.submit(mma, 'MMA fan', '<b>Excited</b>', 'one', 'form-one')
        self.store.submit(boxing, 'Boxing fan', 'New event', 'two', 'form-two')
        mma_id = self.store.approved(mma)[0].id
        action = f'{self.queue}/{mma_id}'
        self.assertEqual(self.guest.get(self.queue).location, self.login)
        guest_csrf = self.csrf(self.guest, self.login)
        self.assertEqual(self.guest.post(action, data={'csrf': guest_csrf, 'action': 'remove'}).status_code, 403)

        self.sign_in()
        queue = self.owner.get(self.queue)
        self.assertEqual(queue.headers['Cache-Control'], 'no-store')
        self.assertEqual(queue.headers['X-Robots-Tag'], 'noindex')
        self.assertIn(b'&lt;b&gt;Excited&lt;/b&gt;', queue.data)
        self.assertIn(f'/regional/events/{mma}#discussion'.encode(), queue.data)
        self.assertIn(f'/regional/events/{boxing}#discussion'.encode(), queue.data)
        self.assertNotIn(b'>Approve<', queue.data)

        csrf = self.csrf(self.owner, self.queue)
        self.assertEqual(self.owner.post(action, data={'action': 'remove'}).status_code, 400)
        self.assertEqual(self.owner.post(action, data={'csrf': csrf, 'action': 'other'}).status_code, 400)
        self.assertEqual(self.owner.post(action, data={'csrf': csrf, 'action': 'remove'}).status_code, 303)
        stale = self.owner.post(action, data={'csrf': csrf, 'action': 'remove'}, follow_redirects=True)
        self.assertIn(b'no longer published', stale.data)
        self.assertEqual(self.store.approved(mma), [])
        self.assertEqual(len(self.store.approved(boxing)), 1)

    def test_older_private_submissions_still_require_owner_approval(self):
        slug = 'battle-at-the-hive-5'
        self.store.submit(slug, 'Fan', 'Legacy submission', 'older', 'one')
        comment_id = self.store.recent()[0].id
        with closing(sqlite3.connect(self.store.db_file)) as conn, conn:
            conn.execute("UPDATE regional_comments SET status = 'pending' WHERE id = ?", (comment_id,))
        self.sign_in()
        queue = BeautifulSoup(self.owner.get(self.queue).data, 'html.parser')
        self.assertNotIn('Legacy submission', queue.get_text())
        path = queue.find('a', string='Review previously submitted comments')['href']
        pending = BeautifulSoup(self.owner.get(path).data, 'html.parser')
        form = pending.select_one('form:has(button[value=approve])')
        self.owner.post(form['action'], data={'action': 'approve', 'csrf': form.select_one('[name=csrf]')['value']})
        self.assertEqual(self.store.approved(slug)[0].id, comment_id)

    def test_monday_finish_moderation_links_to_the_correct_edition(self):
        self.store.submit(MONDAY_FINISH_SLUG, 'Fan', 'Go Boise!', 'fan', 'one',
                          thread_key='story:2026-year-end', thread_title='California Took First')
        self.sign_in()
        queue = BeautifulSoup(self.owner.get(self.queue).data, 'html.parser')
        link = queue.find('a', href='/regional/monday-finish/2026-year-end#discussion')
        self.assertEqual(link.text, 'The Monday Finish · California Took First')
        form = queue.select_one('form:has(button[value=remove])')
        self.owner.post(form['action'], data={'action': 'remove', 'csrf': form.select_one('[name=csrf]')['value']})
        self.assertEqual(self.store.recent(), [])

    def test_thread_links_and_pagination(self):
        slug = 'battle-at-the-hive-5'
        interviews = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=interviews))
        self.enterContext(patch('interview_preview.MODERATION_PAGE_SIZE', 1))
        bout = ('Jayden Allanach', 'Ryan Harwell')
        item = Interview(*bout, status='Published', title='Gym talk')
        with interviews.card(slug, write=True) as entries:
            entries[bout] = item
        self.store.submit(slug, 'Fan', 'Story comment', 'one', 'one', thread_key='story:first-time-fan')
        self.store.submit(slug, 'Fan', 'Interview comment', 'two', 'two', thread_key=interview_thread_key(item))
        self.sign_in()
        first = BeautifulSoup(self.owner.get(self.queue).data, 'html.parser')
        self.assertIsNotNone(first.find('a', href=f'/regional/events/{slug}/interviews/{interview_article_key(item)}#discussion'))
        second_path = first.select_one('a[rel=next]')['href']
        second = BeautifulSoup(self.owner.get(second_path).data, 'html.parser')
        self.assertIsNotNone(second.select_one('a[rel=prev]'))
        self.assertIsNotNone(second.find('a', href=f'/regional/events/{slug}/stories/first-time-fan#discussion'))
        form = second.select_one('form:has(button[value=remove])')
        after = self.owner.post(form['action'], data={'action': 'remove', 'csrf': form.select_one('[name=csrf]')['value']},
                                follow_redirects=True)
        self.assertIn(b'Interview comment', after.data)
        self.assertNotIn(b'Story comment', after.data)

    def test_moderation_navigation_preserves_unseen_comments_when_earlier_rows_are_removed(self):
        self.enterContext(patch('interview_preview.MODERATION_PAGE_SIZE', 2))
        self.sign_in()
        for pending, slug in ((False, 'battle-at-the-hive-5'), (True, 'boxing-692278')):
            with self.subTest(pending=pending):
                with patch('regional_discussion_store.time', return_value=1700000000):
                    for n in range(5):
                        self.store.submit(slug, 'Reader', f'Comment {n}', f'{slug}-{n}', 'form',
                                          thread_key='story:preview', thread_title='Card preview')
                if pending:
                    with closing(sqlite3.connect(self.store.db_file)) as conn, conn:
                        conn.execute("UPDATE regional_comments SET status='pending' WHERE event_slug=?", (slug,))
                path = self.queue + '?event=' + slug + ('&status=pending' if pending else '')
                shown = BeautifulSoup(self.owner.get(path).data, 'html.parser')
                next_page = shown.select_one('a[rel=next]')['href']
                comments = self.store.pending(slug=slug) if pending else self.store.recent(slug=slug)
                # Another moderator acts on the page boundary after the first editor has read it.
                if pending:
                    self.store.moderate(comments[1].id, 'approve')
                else:
                    self.store.remove(comments[1].id)
                second = BeautifulSoup(self.owner.get(next_page).data, 'html.parser')
                self.assertEqual([p.text for p in second.select('.desk-comment-body')],
                                 [comment.body for comment in comments[2:4]])
                back = BeautifulSoup(self.owner.get(second.select_one('a[rel=prev]')['href']).data, 'html.parser')
                self.assertEqual([p.text for p in back.select('.desk-comment-body')], [comments[0].body])

    def test_production_desk_can_continue_a_legacy_bookmark_as_new_posts_arrive(self):
        self.enterContext(patch('interview_preview.MODERATION_PAGE_SIZE', 1))
        app = create_app(self.store.db_file, discussion_database_url='')
        with patch.dict(os.environ, INTERVIEW_DATABASE_URL='unused', INTERVIEW_SESSION_KEY='session-' * 6,
                        INTERVIEW_OWNER_KEY_HASH=hashlib.sha256(b'owner').hexdigest()), patch(
                'interview_preview.settings', return_value=('', '')):
            enable_production_interview_desk(app)
        owner = app.test_client()
        base = 'https://hotdogfighting.com'
        with owner.session_transaction(base_url=base) as auth:
            auth['interview_owner'] = int(time()) + 300
        slug = 'battle-at-the-hive-5'
        for n in range(3):
            self.store.submit(slug, 'Reader', f'Original comment {n}', str(n), 'form', thread_key='story:first-time-fan')
        bookmarked = BeautifulSoup(owner.get(self.queue + '?page=2', base_url=base).data, 'html.parser')
        self.assertIn('Original comment 1', bookmarked.get_text())
        next_url = bookmarked.select_one('a[rel=next]')['href']
        self.store.submit(slug, 'Another reader', 'Newer comment', 'new', 'form')
        following = BeautifulSoup(owner.get(next_url, base_url=base).data, 'html.parser')
        self.assertIn('Original comment 0', following.get_text())
        self.assertNotIn('Original comment 1', following.get_text())
        self.assertIsNone(following.select_one('a[rel=next]'))
        self.assertEqual(owner.get(self.queue + '?following=0.1&preceding=0.1', base_url=base).status_code, 404)

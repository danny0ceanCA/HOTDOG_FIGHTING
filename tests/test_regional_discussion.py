import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE
from app import create_app
from interview_preview import register_interview_desk
from interview_storage import Interview, InterviewStore


class RegionalDiscussionTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    card = '/regional/events/' + slug
    boxing = '/regional/events/boxing-692278'

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.app = create_app(Path(folder) / 'news.db', discussion_database_url='')
        self.client = self.app.test_client()
        self.store = self.app.extensions['regional_discussions']

    def form(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.data, 'html.parser')
        return page.select_one('#discussion [name=csrf]')['value']

    def data(self, token, text='Looking forward to this card.'):
        return {'csrf': token, 'display_name': 'Fan', 'body': text}

    def test_submit_receipt_retry_and_publication_only_on_the_matching_board(self):
        token = self.form('/amateur/events/' + self.slug)
        text = '<b>Good luck!</b>'
        for message in (b'Your comment is posted.', b'You already submitted this comment.'):
            response = self.client.post(self.card + '/comments', data=self.data(token, text))
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.location, self.card + '#discussion')
            self.assertIn(message, self.client.get(response.location).data)
        reader = self.app.test_client()
        self.assertEqual(len(self.store.approved(self.slug)), 1)
        self.assertIn(b'&lt;b&gt;Good luck!&lt;/b&gt;', reader.get(self.card).data)
        self.assertNotIn(b'Good luck!', reader.get(self.boxing).data)
        story = reader.get(self.card + '/stories/first-time-fan')
        self.assertNotIn(b'Good luck!', story.data)
        self.assertIn((self.card + '#discussion').encode(), story.data)

    def test_story_comment_is_immediate_and_bound_to_the_published_story(self):
        path = self.card + '/stories/first-time-fan'
        token = self.form(path.replace('/regional/', '/amateur/'))
        note = 'Loved the first-time fan guide.'
        with patch.dict(ARTICLES_BY_EVENT[self.slug], {'recap': {'title': 'Recap', 'type': 'Report'}}):
            other_story = self.card + '/stories/recap'
            for other in (self.card, other_story):
                self.assertEqual(self.client.post(other + '/comments', data=self.data(token, note)).status_code, 400)
            missing = self.card + '/stories/missing/comments'
            self.assertEqual(self.client.post(missing, data=self.data(token)).status_code, 404)
            post = self.client.post(path + '/comments', data=self.data(token, note))
            self.assertEqual(post.location, path + '#discussion')
            reader = self.app.test_client()
            self.assertIn(note.encode(), reader.get(path).data)
            for other in (self.card, other_story):
                self.assertNotIn(note.encode(), reader.get(other).data)

    def test_interview_thread_follows_fighter_after_reorder_and_requires_publication(self):
        interviews = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=interviews))
        register_interview_desk(self.app, '', 'test-owner-hash')
        bouts = COVERAGE[self.slug]['bouts']
        first, second = bouts[0][:2], bouts[1][:2]
        with interviews.card(self.slug, write=True) as entries:
            for pair in (first, second):
                entries[pair] = Interview(*pair, status='Published', title='Fight night', body='An interview.')
        path = self.card + '/interviews/'
        token = self.form(path + '0')
        text = 'Loved hearing about this training camp.'
        post = self.client.post(path + '0/comments', data=self.data(token, text))
        self.assertEqual(post.location, path + '0#discussion')
        reader = self.app.test_client()
        self.assertIn(text.encode(), reader.get(path + '0').data)
        self.assertNotIn(text.encode(), reader.get(self.card).data)
        with patch.dict(COVERAGE[self.slug], {'bouts': [bouts[1], bouts[0], *bouts[2:]]}):
            self.assertNotIn(text.encode(), reader.get(path + '0').data)
            self.assertIn(text.encode(), reader.get(path + '2').data)
            self.assertEqual(self.client.post(path + '0/comments', data=self.data(token)).status_code, 400)
        with interviews.card(self.slug, write=True) as entries:
            entries[first].status = 'Draft ready'
        self.assertEqual(reader.get(path + '0').status_code, 404)
        self.assertEqual(self.client.post(path + '0/comments', data=self.data(token)).status_code, 404)

    def test_submission_requires_existing_event_valid_input_and_matching_browser_form(self):
        path = self.boxing + '/comments'
        token = self.form(self.card)
        self.assertEqual(self.client.post(path, data=self.data(token)).status_code, 400)
        other = self.app.test_client()
        self.assertEqual(other.post(self.card + '/comments', data=self.data(token)).status_code, 400)
        self.assertEqual(self.client.post('/regional/events/missing/comments', data=self.data(token)).status_code, 404)
        response = self.client.post(path, data=self.data(self.form(self.boxing), 'a' * 1201))
        self.assertEqual(response.status_code, 422)
        self.assertIn(b'a' * 1201, response.data)
        self.assertEqual(self.store.pending(), [])
        self.assertEqual(self.store.recent(), [])

    def test_spam_limit_and_retry_after(self):
        for _ in range(3):
            response = self.client.post(self.card + '/comments', data=self.data(self.form(self.card)))
            self.assertEqual(response.status_code, 303)
        capped = self.client.post(self.boxing + '/comments', data=self.data(self.form(self.boxing)))
        self.assertEqual(capped.status_code, 429)
        self.assertEqual(capped.headers['Retry-After'], '600')

    def test_outage_keeps_card_visible_and_preserves_unconfirmed_submission(self):
        token = self.form(self.card)
        with patch.object(self.store, 'approved', side_effect=sqlite3.OperationalError), \
                patch.object(self.store, 'submit', side_effect=sqlite3.OperationalError):
            public = self.client.get(self.card)
            self.assertEqual(public.status_code, 200)
            self.assertIn(b'Bout Lineup', public.data)
            self.assertIn(b'board is temporarily unavailable', public.data)
            failed = self.client.post(self.card + '/comments', data=self.data(token))
            self.assertEqual(failed.status_code, 503)
            form = BeautifulSoup(failed.data, 'html.parser').select_one('#discussion form')
            self.assertEqual(form.select_one('textarea').text, 'Looking forward to this card.')
            self.assertEqual(form.select_one('[name=csrf]')['value'], token)

    def test_newest_first_pagination(self):
        with patch('regional_discussion.COMMENTS_PER_PAGE', 2):
            for name in ['One', 'Two', 'Three']:
                self.store.submit(self.slug, name, name, name, 'test')
            page = BeautifulSoup(self.client.get(self.card).data, 'html.parser')
            self.assertEqual([el.text for el in page.select('.discussion-byline strong')], ['Three', 'Two'])
            older = page.find('a', string='Older comments')['href']
            page = BeautifulSoup(self.client.get(older).data, 'html.parser')
            self.assertEqual([el.text for el in page.select('.discussion-byline strong')], ['One'])
            self.assertEqual(page.find('a', string='Newer comments')['href'], self.card + '#discussion')

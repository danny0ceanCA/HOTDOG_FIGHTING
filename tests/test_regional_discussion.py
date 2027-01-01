import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE
from app import create_app
from interview_preview import interview_article_key, register_interview_desk
from interview_storage import Interview, InterviewStore
from regional_fixtures import hive_before_results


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

    def assert_confirmation_redirect(self, response, path):
        self.assertEqual(response.status_code, 303)
        location = urlsplit(response.location)
        self.assertEqual((location.path, location.fragment), (path, 'discussion'))
        query = parse_qs(location.query)
        self.assertEqual(set(query), {'comment_receipt'})
        self.assertRegex(query['comment_receipt'][0], r'^[A-Za-z0-9_-]{16}$')

    def test_submit_receipt_retry_and_publication_only_on_the_matching_board(self):
        token = self.form('/amateur/events/' + self.slug)
        text = '<b>Good luck!</b>'
        for outcome, message in [('posted', b'Your comment is posted.'),
                                 ('duplicate', b'You already submitted this comment.')]:
            response = self.client.post(self.card + '/comments', data=self.data(token, text))
            self.assert_confirmation_redirect(response, self.card)
            self.assertNotIn(b'data-comment-result=', self.client.get(self.boxing).data)
            receipt = self.client.get(response.location)
            self.assertIn(message, receipt.data)
            self.assertIn(f'data-comment-result="{outcome}"'.encode(), receipt.data)
            self.assertNotIn(b'data-comment-result=', self.client.get(response.location).data)
        reader = self.app.test_client()
        self.assertEqual(len(self.store.approved(self.slug)), 1)
        self.assertIn(b'&lt;b&gt;Good luck!&lt;/b&gt;', reader.get(self.card).data)
        self.assertNotIn(b'Good luck!', reader.get(self.boxing).data)
        story = reader.get(self.card + '/stories/first-time-fan')
        self.assertNotIn(b'Good luck!', story.data)
        self.assertNotIn((self.card + '#discussion').encode(), story.data)
        self.assertIsNotNone(BeautifulSoup(story.data, 'html.parser').select_one('#discussion form'))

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
            self.assert_confirmation_redirect(post, path)
            reader = self.app.test_client()
            self.assertIn(note.encode(), reader.get(path).data)
            for other in (self.card, other_story):
                self.assertNotIn(note.encode(), reader.get(other).data)

    def test_event_coverage_orders_articles_and_interviews_together_by_publication_time(self):
        interviews = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=interviews))
        register_interview_desk(self.app, '', 'test-owner-hash')
        pair = COVERAGE[self.slug]['bouts'][0][:2]
        with interviews.card(self.slug, write=True) as entries:
            entries[pair] = Interview(*pair, status='Published', title='Afternoon interview',
                                      body='An interview.', published_at='2026-12-11T14:00:00-08:00')
        articles = {
            'guide': dict(title='Event guide', type='Feature', published_on='2026-12-11'),
            'late': dict(title='Evening article', type='Report', published_on='2026-12-11', poll_pair=pair,
                         published_at='2026-12-11T23:00:00+00:00'),
            'early': dict(title='Morning article', type='Report', published_on='2026-12-11', poll_pair=pair,
                          published_at='2026-12-11T17:00:00+00:00'),
        }
        with patch.dict(ARTICLES_BY_EVENT, {self.slug: articles}):
            response = self.client.get(self.card)
        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.data, 'html.parser')
        headlines = page.select('section[aria-labelledby="coverage-heading"] .story-title')
        self.assertFalse(page.select('.fight-related .story-title'))
        self.assertEqual(len(page.select('.fight-others .story-title')), 4)
        self.assertEqual([headline.get_text() for headline in headlines],
                         ['Evening article', 'Afternoon interview', 'Morning article', 'Event guide'])
        description = page.find(id=headlines[1]['aria-describedby'])
        self.assertIn('fight-sr', description['class'])
        self.assertEqual(description.get_text(strip=True), 'Interview')

    def test_interview_thread_follows_fighter_after_reorder_and_requires_publication(self):
        self.enterContext(hive_before_results())
        interviews = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=interviews))
        register_interview_desk(self.app, '', 'test-owner-hash')
        bouts = COVERAGE[self.slug]['bouts']
        first, second = bouts[0][:2], bouts[1][:2]
        with interviews.card(self.slug, write=True) as entries:
            for pair in (first, second):
                entries[pair] = Interview(*pair, status='Published', title='Fight night', body='An interview.')
        base = self.card + '/interviews/'
        path = base + interview_article_key(Interview(*first))
        other = base + interview_article_key(Interview(*second))
        token = self.form(path)
        text = 'Loved hearing about this training camp.'
        post = self.client.post(path + '/comments', data=self.data(token, text))
        self.assert_confirmation_redirect(post, path)
        reader = self.app.test_client()
        self.assertIn(text.encode(), reader.get(path).data)
        self.assertNotIn(text.encode(), reader.get(self.card).data)
        with patch.dict(COVERAGE[self.slug], {'bouts': [bouts[1], bouts[0], *bouts[2:]]}):
            self.assertNotIn(text.encode(), reader.get(other).data)
            self.assertIn(text.encode(), reader.get(path).data)
            self.assertEqual(self.client.post(other + '/comments', data=self.data(token)).status_code, 400)
            for old in [base + '0', base.replace('/regional/', '/amateur/') + '0']:
                self.assertEqual(reader.get(old).location, path)
                self.assertIn(text.encode(), reader.get(old, follow_redirects=True).data)
        with patch.dict(COVERAGE[self.slug], {'bouts': bouts[1:]}):
            page = reader.get(path)
            self.assertIn(text.encode(), page.data)
            self.assertEqual(BeautifulSoup(page.data, 'html.parser').select_one('.story-event-button')['href'], self.card)
            self.assertIn(path.encode(), reader.get(self.card).data)
            self.assertIn(path.encode(), reader.get('/regional/mma').data)
            self.assertEqual(reader.get(base + '0').location, path)
        with interviews.card(self.slug, write=True) as entries:
            entries[first].status = 'Draft ready'
        self.assertEqual(reader.get(path).status_code, 404)
        self.assertEqual(reader.get(base + '0').status_code, 404)
        self.assertEqual(self.client.post(path + '/comments', data=self.data(token)).status_code, 404)

    def test_submission_requires_existing_event_valid_input_and_matching_browser_form(self):
        path = self.boxing + '/comments'
        token = self.form(self.card)
        expired = self.client.post(path, data=self.data(token))
        self.assertEqual(expired.status_code, 400)
        self.assertIn(b'data-comment-result="expired"', expired.data)
        other = self.app.test_client()
        self.assertEqual(other.post(self.card + '/comments', data=self.data(token)).status_code, 400)
        self.assertEqual(self.client.post('/regional/events/missing/comments', data=self.data(token)).status_code, 404)
        response = self.client.post(path, data=self.data(self.form(self.boxing), 'a' * 1201))
        self.assertEqual(response.status_code, 422)
        self.assertIn(b'data-comment-result="invalid"', response.data)
        self.assertIn(b'a' * 1201, response.data)
        self.assertEqual(self.store.pending(), [])
        self.assertEqual(self.store.recent(), [])

    def test_two_tabs_receive_only_their_own_one_time_confirmations(self):
        path = self.card + '/stories/first-time-fan'
        posted = []
        for text, revision in [('The opener was great.', 'a' * 32), ('The whole card delivered.', 'b' * 32)]:
            page = BeautifulSoup(self.client.get(path).data, 'html.parser')
            form = page.select_one('#discussion form')
            data = self.data(form.select_one('[name=csrf]')['value'], text)
            response = self.client.post(path + '/comments', data=dict(data, draft_revision=revision))
            posted.append((response.location, form['data-form-id'], revision))
        self.assertNotEqual(posted[0][0], posted[1][0])
        self.assertNotIn(b'data-comment-result=', self.client.get(path).data)
        other = self.app.test_client()
        for location, form_id, revision in reversed(posted):
            self.assertNotIn(b'data-comment-result=', other.get(location).data)
            own = BeautifulSoup(self.client.get(location).data, 'html.parser').select_one('#discussion')
            self.assertEqual(own.get('data-acknowledged-form'), form_id)
            self.assertEqual(own.get('data-acknowledged-revision'), revision)
            self.assertEqual(own.get('data-comment-result'), 'posted')
            self.assertNotIn(b'data-comment-result=', self.client.get(location).data)

    def test_spam_limit_and_retry_after(self):
        for _ in range(3):
            response = self.client.post(self.card + '/comments', data=self.data(self.form(self.card)))
            self.assertEqual(response.status_code, 303)
        token = self.form(self.boxing)
        capped = self.client.post(self.boxing + '/comments', data=self.data(token))
        self.assertEqual(capped.status_code, 429)
        self.assertIn(b'data-comment-result="rate_limited"', capped.data)
        self.assertEqual(capped.headers['Retry-After'], '600')
        form = BeautifulSoup(capped.data, 'html.parser').select_one('#discussion form')
        self.assertEqual(form.select_one('[name=csrf]')['value'], token)

    def test_reusing_posted_form_with_new_text_preserves_the_new_draft(self):
        token = self.form(self.card)
        self.client.post(self.card + '/comments', data=self.data(token, 'First message'))
        response = self.client.post(self.card + '/comments', data=self.data(token, 'Another thought'))
        self.assertEqual(response.status_code, 409)
        self.assertIn(b'data-comment-result="form_reused"', response.data)
        form = BeautifulSoup(response.data, 'html.parser').select_one('#discussion form')
        new_token = form.select_one('[name=csrf]')['value']
        self.assertNotEqual(new_token, token)
        self.assertEqual(form.select_one('textarea').text, 'Another thought')
        self.assertEqual(len(self.store.recent()), 1)
        retry = self.client.post(self.card + '/comments', data=self.data(new_token, 'Another thought'))
        self.assertEqual(retry.status_code, 303)
        self.assertEqual([c.body for c in self.store.recent()], ['Another thought', 'First message'])

    def test_multiline_post_accepts_browser_newlines_at_character_limit(self):
        text = 'a' * 1198 + '\r\nb'
        response = self.client.post(self.card + '/comments', data=self.data(self.form(self.card), text))
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.store.approved(self.slug)[0].body, text.replace('\r\n', '\n'))

    def test_unconfirmed_commit_can_be_retried_without_double_posting(self):
        token = self.form(self.card)
        submit = self.store.submit

        def lost_ack(*args, **kwargs):
            submit(*args, **kwargs)
            raise sqlite3.OperationalError('connection closed')

        with patch.object(self.store, 'submit', side_effect=lost_ack):
            failed = self.client.post(self.card + '/comments', data=self.data(token))
            self.assertEqual(failed.status_code, 503)
        form = BeautifulSoup(failed.data, 'html.parser').select_one('#discussion form')
        retried = self.client.post(form['action'], data=self.data(form.select_one('[name=csrf]')['value']))
        self.assertEqual(retried.status_code, 303)
        self.assertEqual(len(self.store.approved(self.slug)), 1)

    def test_retrying_an_unconfirmed_comment_after_form_expiry_does_not_post_twice(self):
        clock = self.enterContext(patch('itsdangerous.timed.TimestampSigner.get_timestamp', return_value=1_800_000_000))
        for path, thread in ((self.card, ''), (self.card + '/stories/first-time-fan', 'story:first-time-fan')):
            with self.subTest(path=path):
                self.client = self.app.test_client()
                token = self.form(path)
                submit = self.store.submit

                def lose_response(*args, **kwargs):
                    submit(*args, **kwargs)
                    raise sqlite3.OperationalError('connection closed after commit')

                with patch.object(self.store, 'submit', side_effect=lose_response):
                    response = self.client.post(path + '/comments', data=self.data(token))
                self.assertEqual(response.status_code, 503)
                clock.return_value += 24 * 3600 + 1
                expired = self.client.post(path + '/comments', data=self.data(token))
                self.assertEqual(expired.status_code, 400)
                form = BeautifulSoup(expired.data, 'html.parser').select_one('#discussion form')
                refreshed = form.select_one('[name=csrf]')['value']
                self.assertNotEqual(refreshed, token)
                receipt = self.client.post(form['action'], data=self.data(refreshed), follow_redirects=True)
                self.assertEqual(len(self.store.approved(self.slug, thread_key=thread)), 1)
                self.assertIn(b'You already submitted this comment.', receipt.data)

    def test_renewing_an_unused_expired_form_preserves_the_draft_until_confirmation(self):
        with patch('itsdangerous.timed.TimestampSigner.get_timestamp', return_value=1_800_000_000) as clock:
            token = self.form(self.card)
            clock.return_value += 24 * 3600 + 1
            response = self.client.post(self.card + '/comments', data=self.data(token, 'Good luck in the opener!'))
            self.assertEqual(response.status_code, 400)
            self.assertEqual(self.store.recent(), [])
            form = BeautifulSoup(response.data, 'html.parser').select_one('#discussion form')
            self.assertEqual(form.select_one('textarea').text, 'Good luck in the opener!')
            receipt = self.client.post(form['action'], data=self.data(form.select_one('[name=csrf]')['value'],
                                                                      'Good luck in the opener!'), follow_redirects=True)
            self.assertEqual([c.body for c in self.store.approved(self.slug)], ['Good luck in the opener!'])
            self.assertIn(b'Your comment is posted.', receipt.data)

    def test_validation_after_lost_response_cannot_repost_a_corrected_draft(self):
        path = self.card + '/comments'
        original = self.data(self.form(self.card))
        self.client.post(path, data=original)  # The browser missed this successful response.
        for fields in (dict(display_name=''), dict(body='')):
            invalid = self.client.post(path, data={**original, **fields})
            self.assertEqual(invalid.status_code, 422)
            form = BeautifulSoup(invalid.data, 'html.parser').select_one('#discussion form')
            retry = self.client.post(path, data={**original, 'csrf': form.select_one('[name=csrf]')['value']})
            self.assertEqual(retry.status_code, 303)
            self.assertEqual(len(self.store.approved(self.slug)), 1)

    def test_outage_keeps_card_visible_and_preserves_unconfirmed_submission(self):
        self.enterContext(hive_before_results())
        token = self.form(self.card)
        with patch.object(self.store, 'approved', side_effect=sqlite3.OperationalError), \
                patch.object(self.store, 'submit', side_effect=sqlite3.OperationalError):
            public = self.client.get(self.card)
            self.assertEqual(public.status_code, 200)
            self.assertIn(b'Bout Lineup', public.data)
            self.assertIn(b'board is temporarily unavailable', public.data)
            self.assertNotIn(b'data-comment-result=', public.data)
            failed = self.client.post(self.card + '/comments', data=self.data(token))
            self.assertEqual(failed.status_code, 503)
            self.assertIn(b'data-comment-result="unavailable"', failed.data)
            form = BeautifulSoup(failed.data, 'html.parser').select_one('#discussion form')
            self.assertEqual(form.select_one('textarea').text, 'Looking forward to this card.')
            self.assertEqual(form.select_one('[name=csrf]')['value'], token)

    def test_board_outage_keeps_all_official_results_visible(self):
        with patch.object(self.store, 'approved', side_effect=sqlite3.OperationalError):
            response = self.client.get(self.card)
        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual(page.select_one('#bout-card-heading').text, 'Official Results')
        self.assertEqual(len(page.select('.bout-result')), 10)
        self.assertIn('board is temporarily unavailable', page.get_text())

    def test_newest_first_pagination(self):
        with patch('regional_discussion.COMMENTS_PER_PAGE', 2):
            for name in ['One', 'Two', 'Three']:
                self.store.submit(self.slug, name, name, name, 'test')
            page = BeautifulSoup(self.client.get(self.card).data, 'html.parser')
            self.assertEqual([el.text for el in page.select('.discussion-byline strong')], ['Three', 'Two'])
            older = page.find('a', string='Older comments')['href']
            page = BeautifulSoup(self.client.get(older).data, 'html.parser')
            self.assertEqual([el.text for el in page.select('.discussion-byline strong')], ['One'])
            newer = self.client.get(page.find('a', string='Newer comments')['href'])
            page = BeautifulSoup(newer.data, 'html.parser')
            self.assertEqual([el.text for el in page.select('.discussion-byline strong')], ['Three', 'Two'])

    def test_comment_pages_stay_contiguous_while_people_post_and_moderate(self):
        with patch('regional_discussion.COMMENTS_PER_PAGE', 2):
            for name in ['One', 'Two', 'Three', 'Four', 'Five']:
                self.store.submit(self.slug, name, name, name, 'test')
            first = BeautifulSoup(self.client.get(self.card).data, 'html.parser')
            older = first.find('a', string='Older comments')['href']
            self.store.submit(self.slug, 'Six', 'Six', 'Six', 'test')
            second = BeautifulSoup(self.client.get(older).data, 'html.parser')
            self.assertEqual([el.text for el in second.select('.discussion-byline strong')], ['Three', 'Two'])
            newest = self.store.approved(self.slug)
            for c in newest:
                if c.display_name in ('Six', 'Five', 'Four'):
                    self.store.remove(c.id)
            third_url = second.find('a', string='Older comments')['href']
            third = BeautifulSoup(self.client.get(third_url).data, 'html.parser')
            self.assertEqual([el.text for el in third.select('.discussion-byline strong')], ['One'])
            self.store.remove(newest[-1].id)
            stale = self.client.get(third_url)
            self.assertEqual(stale.location, self.card + '#discussion')

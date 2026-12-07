from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from interview_articles import article_card, process_articles, queue_article
from interview_preview import DEMO_PASSCODE, create_preview_app
from interview_storage import Interview, InterviewStore


class LocalDeskEditorialTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    pair = ('Jayden Allanach', 'Ryan Harwell')
    login = '/interview-desk/login'
    review = '/interview-desk/battle-at-the-hive-5/0/review'

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('', '')):
            self.app = create_preview_app(Path(folder) / 'news.db', database_url='')
        self.client = self.app.test_client()

    def open_coach_draft(self):
        with self.client.session_transaction() as session:
            session.update(csrf='owner', interview_owner=datetime.now(timezone.utc).timestamp() + 3600)
        item = Interview(*self.pair, interview_kind='coach', coach_name='Coach Rivera', status='Draft ready',
                         title='Camp report', body='Original copy.', auto_publish_consent=True,
                         transcript=[['Coach', 'Our whole corner has been training together.']])
        queue_article(item, datetime.now(timezone.utc) - timedelta(minutes=15))
        with self.store.card(self.slug, write=True) as entries:
            entries[item.storage_pair] = item
        page = BeautifulSoup(self.client.get('/interview-desk?event=' + self.slug).data, 'html.parser')
        row = page.find(attrs={'data-fighter-row': True, 'data-name': self.pair[0]})
        review = row.find('a', string='Review coach interview')['href']
        form = BeautifulSoup(self.client.get(review).data, 'html.parser').select_one('form:has(textarea[name=body])')
        self.assertIn('Saving this draft cancels automatic publication.', form.get_text())
        fields = {field['name']: field['value'] for field in form.select('input[type=hidden]')}
        return item, form['action'], dict(fields, title='Edited headline', body='Edited copy.', action='save')

    def test_inflight_writer_preserves_owner_edits_from_coach_row(self):
        item, url, edits = self.open_coach_draft()

        def edit_while_writer_is_running(*args):
            self.assertEqual(self.client.post(url, data=edits).status_code, 302)
            return 'Generated headline', 'Generated copy.', {}

        with patch('interview_articles.write_feature', side_effect=edit_while_writer_is_running) as writer:
            for _ in range(2):
                process_articles(self.store, 'test', 'model', lambda slug: COVERAGE[slug], self.app.logger)
        writer.assert_called_once()
        with self.store.card(self.slug) as entries:
            saved = entries[item.storage_pair]
            self.assertEqual((saved.status, saved.article_state, saved.title, saved.body),
                             ('Draft ready', 'manual', 'Edited headline', 'Edited copy.'))
            self.assertEqual(saved.transcript, item.transcript)
        self.assertEqual(self.store.publications(self.slug), [])

    def test_change_in_writer_state_invalidates_open_coach_editor(self):
        item, url, edits = self.open_coach_draft()
        with self.store.card(self.slug, write=True) as entries:
            entries[item.storage_pair].article_state = 'review'
        self.assertEqual(self.client.post(url, data=dict(edits, action='publish')).status_code, 409)
        with self.store.card(self.slug) as entries:
            saved = entries[item.storage_pair]
            self.assertEqual((saved.status, saved.article_state, saved.title), ('Draft ready', 'review', item.title))

    def test_withdrawing_an_older_scheduled_coach_article_keeps_it_private(self):
        item, url, _ = self.open_coach_draft()
        with self.store.card(self.slug, write=True) as entries:
            saved = entries[item.storage_pair]
            # Older local editors could publish without clearing the writer's schedule.
            saved.status, saved.article_state = 'Published', 'written'
            saved.published_at = saved.article_run_after = saved.publish_after
            saved.article_card = article_card(COVERAGE[self.slug], saved)
        page = BeautifulSoup(self.client.get('/interview-desk?event=' + self.slug).data, 'html.parser')
        coach = page.select_one('.dr-coach-record')
        public_link = coach.find('a', string='Read article')['href']
        reader = self.app.test_client()
        self.assertEqual(reader.get(public_link).status_code, 200)
        editor = BeautifulSoup(self.client.get(url).data, 'html.parser').select_one('form:has(textarea[name=body])')
        fields = {field['name']: field['value'] for field in editor.select('input[type=hidden]')}
        response = self.client.post(url, data=dict(fields, action='withdraw', title=item.title, body=item.body))
        self.assertEqual(response.status_code, 302)
        process_articles(self.store, 'test', 'model', lambda slug: COVERAGE[slug], self.app.logger)
        self.assertEqual(reader.get(public_link).status_code, 404)
        with self.store.card(self.slug) as entries:
            saved = entries[item.storage_pair]
            self.assertEqual((saved.status, saved.article_state), ('Draft ready', 'manual'))
            self.assertEqual(saved.transcript, item.transcript)

    def test_local_sign_in_and_private_transcript_review(self):
        transcript = [('Interviewer', 'How did camp go?'), ('Fighter', 'Training & recovery.')]
        with self.store.card(self.slug, write=True) as entries:
            entries[self.pair] = Interview(*self.pair, status='Draft ready', title='Camp report',
                                           body='A first draft.', transcript=transcript)
        guest = self.client.get(self.review)
        self.assertEqual(guest.status_code, 403)
        self.assertNotIn(b'How did camp go?', guest.data)

        login = BeautifulSoup(self.client.get(self.login).data, 'html.parser')
        form = login.select_one('form:has(input[type=password])')
        signed_in = self.client.post(self.login, data={'csrf': form.select_one('[name=csrf]')['value'],
                                                       'passcode': DEMO_PASSCODE})
        self.assertEqual(signed_in.status_code, 302)
        review = self.client.get(self.review)
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.headers['Cache-Control'], 'no-store')
        page = BeautifulSoup(review.data, 'html.parser')
        self.assertEqual([p.get_text() for p in page.select('#interview-transcript li p')],
                         [text for _, text in transcript])
        editor = page.select_one('form:has(textarea[name=body])')
        self.assertEqual(editor.select_one('[name=title]')['value'], 'Camp report')
        self.assertEqual(editor.select_one('[name=body]').get_text(), 'A first draft.')
        self.assertEqual(editor.select_one('[value=publish]').get_text(strip=True), 'Publish locally')
        saved = self.client.post(self.review, data={'csrf': editor.select_one('[name=csrf]')['value'],
                                                   'title': 'Edited headline', 'body': 'Edited copy.', 'action': 'save'})
        self.assertEqual(saved.status_code, 302)
        with self.store.card(self.slug) as entries:
            self.assertEqual(entries[self.pair].transcript, transcript)
            self.assertEqual(entries[self.pair].title, 'Edited headline')
            self.assertEqual(entries[self.pair].status, 'Draft ready')
            self.assertEqual(entries[self.pair].article_state, '')

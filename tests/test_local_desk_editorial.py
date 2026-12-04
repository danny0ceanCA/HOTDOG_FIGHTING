from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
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

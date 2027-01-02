import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from interview_preview import create_preview_app
from nationwide_store import NationwideStore


class EmailActivityTests(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.app = create_preview_app(root / 'news.db', database_url='')
        self.app.extensions['nationwide'] = NationwideStore(root / 'mail.db', sqlite=True)
        self.client = self.app.test_client()
        self.path = '/interview-desk/email-activity'
        self.form = dict(csrf='test', title='January', labels='Cafe One\nGym Two',
                         event='https://hotdogfighting.com/regional/events/test-fight')

    def login(self):
        with self.client.session_transaction() as s:
            s.update(interview_owner=4102444800, csrf='test')

    def report(self, url):
        response = self.client.get(url)
        self.assertIn('no-store', response.headers['Cache-Control'])
        return json.loads(BeautifulSoup(response.data, 'html.parser').select_one(
            '[aria-label="Batch link data"]').text)

    def test_access_and_destinations(self):
        self.assertEqual(self.client.get(self.path).status_code, 302)
        self.assertEqual(self.client.post(self.path, data=self.form).status_code, 400)
        self.login()
        self.assertEqual(self.client.get(self.path).status_code, 200)
        for url in ['https://other.org/regional/events/a', '/regional/events/a?private=1', '//other.org']:
            self.assertEqual(self.client.post(self.path, data=dict(self.form, event=url)).status_code, 400)

    def test_distinct_first_signals_no_contact_leak_or_previews(self):
        self.login()
        url = self.client.post(self.path, data=self.form).location
        a, b = self.report(url)
        other_url = self.client.post(self.path, data=self.form).location
        other = self.report(other_url)
        self.assertNotEqual(other[0]['link'], a['link'])
        visitor = self.app.test_client()
        img, link = urlsplit(a['pixel']).path, urlsplit(b['link']).path
        self.assertNotIn('Cafe', img)
        visitor.head(img)
        visitor.get(link, headers={'Sec-Purpose': 'prefetch'})
        visitor.get(link.replace('test-fight', 'another-card'))
        self.assertEqual(self.report(url), [a, b])
        with patch('email_activity.time', return_value=1800000000):
            pixel = visitor.get(img)
            self.assertEqual(pixel.mimetype, 'image/gif')
            self.assertIn('no-store', pixel.headers['Cache-Control'])
            dest = visitor.get(link).location
            self.assertEqual(dest.split('?')[0], '/regional/events/test-fight')
            self.assertNotIn('Gym', dest)
        rows = self.report(url)
        self.assertNotEqual(rows[0]['loaded'], '—')
        self.assertEqual(rows[0]['clicked'], '—')
        self.assertEqual(rows[1]['loaded'], '—')
        self.assertNotEqual(rows[1]['clicked'], '—')
        visitor.get(img)
        visitor.get(link)
        self.assertEqual(rows, self.report(url))
        self.assertEqual(other, self.report(other_url))
        self.assertEqual(visitor.get(url).status_code, 302)

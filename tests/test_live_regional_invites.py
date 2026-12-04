from contextlib import closing
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import enable_production_interview_desk
from interview_storage import InterviewStore


class LiveRegionalInviteTests(unittest.TestCase):
    base = 'https://hotdogfighting.com'
    mma = 'mma-559-fights-129-l1828'
    boxing = 'boxing-700001'
    bouts = [('First Fighter', 'Second Fighter'), ('Third Fighter', 'Fourth Fighter')]

    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        app = create_app(self.db, discussion_database_url='')
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        self.enterContext(patch('interview_preview.settings', return_value=('test-voice', '')))
        with patch.dict(os.environ, dict(INTERVIEW_DATABASE_URL='test', INTERVIEW_SESSION_KEY='test-key-' * 5,
                INTERVIEW_OWNER_KEY_HASH=hashlib.sha256(b'owner').hexdigest(),
                DOT_BRIEF_UPLOAD_KEY_HASH=hashlib.sha256(b'dot').hexdigest())):
            enable_production_interview_desk(app)
        self.owner, self.dot, self.fighter = [app.test_client() for _ in range(3)]
        with closing(sqlite3.connect(self.db)) as conn, conn:
            for slug, sport in [(self.mma, 'mma'), (self.boxing, 'boxing')]:
                card = dict(name='Test ' + sport, date='2026-12-12', venue='Sacramento, CA',
                            url='https://example.org/card', source='Official card')
                conn.execute('INSERT INTO amateur_event_pages VALUES (?,?,?)', (slug, sport, json.dumps(card)))
        for slug in (self.mma, self.boxing):
            self.set_lineup(slug, self.bouts)
        self.post(self.owner, '/interview-desk/login', passcode='owner')
        self.post(self.dot, '/fighter-briefs', action='sign-in', upload_key='dot')

    def set_lineup(self, slug, pairs):
        bouts = [dict(number=n, red=red, blue=blue, details='135 lbs')
                 for n, (red, blue) in enumerate(pairs, 1)]
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT OR REPLACE INTO amateur_bout_lineups VALUES (?,?)', (slug, json.dumps(bouts)))

    def page(self, client, url):
        result = client.get(url, base_url=self.base)
        self.assertEqual(result.status_code, 200, url)
        return BeautifulSoup(result.data, 'html.parser')

    def post(self, client, url, form=None, **fields):
        if form is None:
            form = self.page(client, url)
        csrf = form.select_one('[name=csrf]')['value']
        return client.post(url, base_url=self.base, data=dict(csrf=csrf, **fields))

    def desk(self, slug):
        return self.page(self.owner, '/interview-desk?event=' + slug)

    def invite(self, slug, desk):
        fighter = desk.select_one('input[aria-label="Select First Fighter"]')
        number = fighter['value']
        guard = 'pair-' + number
        fields = {'fighters': number, guard: desk.find('input', attrs={'name': guard})['value']}
        return self.post(self.owner, f'/interview-desk/{slug}/invites', desk, **fields)

    def test_imported_research_is_visible_to_owner_and_personalizes_only_the_matching_invite(self):
        for slug in (self.mma, self.boxing):
            with self.subTest(slug=slug):
                briefs = [dict(fighter=f, opponent=o, background=f'Private {slug} notes for {f}.',
                               verified_on='2026-01-01', questions=['What changed in camp?'],
                               sources=['https://example.org/research'])
                          for f, o in (self.bouts[0], self.bouts[0][::-1])]
                saved = self.post(self.dot, '/fighter-briefs', action='submit', event=slug,
                                  briefs=json.dumps(dict(event=slug, briefs=briefs)))
                self.assertIn(b'2 briefs saved', saved.data)
                desk = self.desk(slug)
                self.assertIn(self.mma, [row['value'] for row in desk.select('#event option')])
                self.assertIn(self.boxing, [row['value'] for row in desk.select('#event option')])
                for brief in briefs:
                    self.assertIn(brief['background'], desk.get_text())
                self.assertIn('What changed in camp?', desk.get_text())
                self.assertIn('https://example.org/research', str(desk))
                self.assertNotIn('Private '+slug, self.page(self.fighter, '/regional/events/'+slug).get_text())
                self.assertEqual(self.dot.get('/interview-desk?event='+slug, base_url=self.base).status_code, 302)
                self.assertIn(self.invite(slug, desk).status_code, (302, 303))
                invite = self.desk(slug).find('a', string='Open fighter view')['href']
                self.assertEqual(urlsplit(invite).netloc, 'hotdogfighting.com')
                path = urlsplit(invite).path
                self.set_lineup(slug, self.bouts[::-1])
                form = self.page(self.fighter, path)
                self.assertNotRegex(form.get_text(), r'(?i)openai|gpt-live')
                self.assertIn('voice service provider', form.get_text())
                self.assertNotIn(briefs[0]['background'], form.get_text())
                self.assertEqual(self.post(self.fighter, path, form, consent='yes').location, '/interview')
                interview = self.page(self.fighter, '/interview')
                self.assertNotRegex(interview.get_text(), r'(?i)openai|gpt-live')
                self.assertNotIn(briefs[0]['background'], interview.get_text())
                answer = BytesIO(b'{"session":{"id":"test-call"},"transport":{"sdp":"answer"}}')
                with patch('interview_voice.urlopen', return_value=answer) as provider, patch('interview_preview.Timer'):
                    voice = self.post(self.fighter, '/interview/voice-session', interview, sdp='v=0')
                self.assertEqual(voice.status_code, 200)
                prompt = json.loads(provider.call_args.args[0].data)['session']['input']
                self.assertIn(briefs[0]['background'], str(prompt))
                self.assertNotIn(briefs[1]['background'], str(prompt))
                self.assertEqual(self.fighter.get(path, base_url=self.base).status_code, 410)
                done = self.post(self.fighter, '/interview', interview,
                                 transcript=json.dumps([['Fighter', 'Camp went well.']]))
                self.assertEqual(done.status_code, 302)
                review = self.desk(slug).find('a', string='Review draft')['href']
                self.assertIn('Camp went well.', self.page(self.owner, review).get_text())
                self.assertEqual(self.dot.get(review, base_url=self.base).status_code, 403)

    def test_replaced_matchup_cannot_create_an_invite_from_old_owner_form(self):
        old = self.desk(self.mma)
        self.set_lineup(self.mma, [('First Fighter', 'New Opponent')])
        self.invite(self.mma, old)
        with self.store.card(self.mma) as entries:
            self.assertFalse(entries)
        self.assertIn(self.invite(self.mma, self.desk(self.mma)).status_code, (302, 303))
        with self.store.card(self.mma) as entries:
            self.assertEqual(set(entries), {('First Fighter', 'New Opponent')})

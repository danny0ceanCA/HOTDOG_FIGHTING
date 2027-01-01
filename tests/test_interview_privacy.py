import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app import create_app
from amateur_coverage import COVERAGE
from interview_preview import enable_production_interview_desk, interview_article_key
from interview_storage import Interview, InterviewStore


class InterviewPrivacyTests(unittest.TestCase):
    base = 'https://hotdogfighting.com'
    desk = '/interview-desk'
    login = '/interview-desk/login'
    submission = '/fighter-briefs'
    owner_key = 'owner-test-passcode'
    submission_key = 'dot-test-passcode'
    invite_action = '/interview-desk/battle-at-the-hive-5/invites'

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = create_app(Path(folder.name) / 'news.db')
        self.db_file = app.config['DB_FILE']
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch.dict(os.environ, {
            'INTERVIEW_DATABASE_URL': 'test-database',
            'INTERVIEW_SESSION_KEY': 'interview-privacy-test-secret-abcdef',
            'INTERVIEW_OWNER_KEY_HASH': hashlib.sha256(self.owner_key.encode()).hexdigest(),
            'DOT_BRIEF_UPLOAD_KEY_HASH': hashlib.sha256(self.submission_key.encode()).hexdigest(),
        }):
            enable_production_interview_desk(app)
            self.owner = app.test_client()
            self.other = app.test_client()

    def csrf(self, client, path):
        page = client.get(path, base_url=self.base)
        return BeautifulSoup(page.data, 'html.parser').select_one('[name=csrf]')['value']

    def login_owner(self, key):
        return self.owner.post(self.login, base_url=self.base,
                               data={'csrf': self.csrf(self.owner, self.login), 'passcode': key})

    def test_production_owner_requires_an_independent_passcode(self):
        page = self.other.get(self.login, base_url=self.base)
        self.assertNotIn(b'frank-preview', page.data)
        self.assertIn('Secure', page.headers['Set-Cookie'])
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        self.assertEqual(self.login_owner('frank-preview').status_code, 401)
        self.assertEqual(self.login_owner(self.submission_key).status_code, 401)
        self.assertEqual(self.login_owner(self.owner_key).status_code, 302)
        self.assertEqual(self.owner.get(self.desk, base_url=self.base).status_code, 200)

    def test_dot_sign_in_cannot_access_invites_or_drafts(self):
        response = self.other.post(self.submission, base_url=self.base, data={
            'csrf': self.csrf(self.other, self.submission), 'action': 'sign-in', 'upload_key': self.submission_key,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.other.get(self.desk, base_url=self.base).location, self.login)
        self.assertEqual(self.other.post(self.invite_action, base_url=self.base, data={
            'csrf': self.csrf(self.other, self.submission), 'fighters': '0',
        }).status_code, 403)
        self.assertEqual(self.other.get('/interview-desk/battle-at-the-hive-5/0/review',
                                        base_url=self.base).status_code, 403)

    def test_dot_imports_only_into_the_current_confirmed_regional_roster(self):
        mma, boxing, unpaired = 'mma-test', 'boxing-123', 'boxing-456'
        event = json.dumps(dict(name='Regional Test', date='2026-12-12'))
        with closing(sqlite3.connect(self.db_file)) as conn, conn:
            conn.executemany('INSERT INTO amateur_event_pages VALUES (?,?,?)',
                             [(mma, 'mma', event), (boxing, 'boxing', event), (unpaired, 'boxing', event)])
            conn.executemany('INSERT INTO amateur_bout_lineups VALUES (?,?)',
                             [(slug, json.dumps([dict(red='Red Corner', blue=opponent)]))
                              for slug, opponent in [(mma, 'Blue MMA'), (boxing, 'Blue Boxing')]])

        path = self.submission + '?event=' + boxing
        fields = {'csrf': self.csrf(self.other, path), 'action': 'sign-in',
                  'upload_key': self.submission_key, 'event': boxing}
        self.assertEqual(self.other.post(path, base_url=self.base, data=fields).location, path)
        page = BeautifulSoup(self.other.get(path, base_url=self.base).data, 'html.parser')
        self.assertIn(mma, [option['value'] for option in page.select('option')])
        self.assertIsNone(page.select_one(f'option[value="{unpaired}"]'))
        self.assertIn('Red Corner vs. Blue Boxing', page.get_text())
        batch = {'event': mma, 'briefs': [dict(fighter='Red Corner', opponent='Blue Boxing',
                 verified_on='2026-01-01', background='Confirmed on the card.',
                 questions=['How was camp?'], sources=['https://example.org/card'])]}
        fields = {'action': 'submit', 'event': boxing, 'csrf': self.csrf(self.other, path)}
        for event_slug, expected in [(mma, 400), (boxing, 200), (boxing, 200)]:
            batch['event'] = event_slug
            reply = self.other.post(path, base_url=self.base, data=dict(fields, briefs=json.dumps(batch)))
            self.assertEqual(reply.status_code, expected)
        self.assertIn(b'0 briefs saved', reply.data)
        self.assertIn('Red Corner', self.store.brief_records(boxing, {'Red Corner': 'Blue Boxing'}))
        self.assertFalse(self.store.brief_records(mma, {'Red Corner': 'Blue MMA'}))
        self.assertEqual(self.other.post(path, base_url=self.base,
                         data=dict(fields, event=unpaired, briefs=json.dumps(batch))).status_code, 404)

    def test_publication_records_first_publish_time_and_california_day(self):
        slug = 'battle-at-the-hive-5'
        bout = ('Jayden Allanach', 'Ryan Harwell')
        with self.store.card(slug, write=True) as entries:
            entries[bout] = Interview(*bout, status='Draft ready')
        self.login_owner(self.owner_key)
        path = f'/interview-desk/{slug}/0/review'
        data = {'csrf': self.csrf(self.owner, path), 'title': 'Fight night', 'body': 'The interview.'}
        self.owner.post(path, base_url=self.base, data=dict(data, action='save'))
        with self.store.card(slug) as entries:
            self.assertIsNone(entries[bout].published_on)

        instant = datetime(2026, 12, 4, 2, tzinfo=timezone.utc)
        with patch('interview_preview.datetime') as clock:
            clock.now.return_value = instant
            response = self.owner.post(path, base_url=self.base, data=dict(data, action='publish'))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(self.owner.post(path, base_url=self.base, data=dict(data, action='publish')).status_code, 404)
            clock.now.assert_called_once_with(timezone.utc)
        with self.store.card(slug) as entries:
            self.assertEqual(entries[bout].published_at, instant.isoformat())
            self.assertEqual(entries[bout].published_on, date(2026, 12, 3))
        published = self.other.get(response.location, base_url=self.base)
        self.assertEqual(published.status_code, 200)
        page = BeautifulSoup(published.data, 'html.parser')
        self.assertIn('public-site', page.body.get('class', []))
        article = page.select_one('main article')
        self.assertEqual(article.h1.get_text(strip=True), 'Fight night')
        self.assertIsNotNone(article.find('time', datetime='2026-12-03'))
        self.assertEqual(article.select_one('[data-share-path]')['data-share-path'], urlsplit(response.location).path)
        self.assertEqual(article.select_one('.story-event-button')['href'], f'/regional/events/{slug}')
        # Rows written before publication tracking have no publication field in details.
        self.assertIsNone(Interview(*bout, status='Published').published_on)

    def test_final_interview_roster_uses_the_fighters_who_competed_even_with_a_stale_feed(self):
        slug = 'battle-at-the-hive-5'
        self.login_owner(self.owner_key)
        stale = [dict(number=1, red='Duncan Ness', blue='Preston Scharf', details='155 lb')]
        self.enterContext(patch.dict(COVERAGE[slug], promoter_bouts=[dict(stale[0], research=True)]))
        for lineup in (None, stale):
            with self.subTest(lineup=lineup), patch('interview_preview.cached_amateur_lineup', return_value=lineup):
                response = self.owner.get(self.desk + '?event=' + slug, base_url=self.base)
                self.assertEqual(response.status_code, 200)
                page = BeautifulSoup(response.data, 'html.parser')
                rows = page.select('[data-fighter-row]')
                self.assertEqual(len(rows), 20)
                opponents = {row['data-name']: row['data-opponent'] for row in rows}
                self.assertEqual(opponents['Preston Scharf'], 'Ciaran Kemptner')
                self.assertNotIn('Duncan Ness', opponents)
                self.assertEqual(page.select_one('#fighter-0')['data-name'], 'Jayden Allanach')

    def test_boxing_interview_uses_the_same_public_card_as_editorial_coverage(self):
        slug = 'boxing-692278'
        pair = ('Red Corner', 'Blue Corner')
        roster = dict(title='Original roster title', sport='Amateur Boxing', bouts=[(*pair, 140, None)])
        with patch.dict(COVERAGE, {slug: roster}):
            store = InterviewStore('', COVERAGE)
            with store.card(slug, write=True) as entries:
                entries[pair] = Interview(*pair, status='Published', title='Boxing interview',
                                          body='Opening paragraph.\n\n“A quote.”', published_at='2026-12-03T18:00:00+00:00')
            with patch('interview_preview.InterviewStore', return_value=store):
                path = f'/regional/events/{slug}/interviews/{interview_article_key(Interview(*pair))}'
                page = BeautifulSoup(self.other.get(path, base_url=self.base).data, 'html.parser')
                self.assertEqual(page.select_one('.story-event-name').get_text(strip=True), 'War in the Bay 2')
                sport = page.select_one('.regional-breadcrumbs a[href="/regional/states/ca?sport=boxing"]')
                self.assertIsNotNone(sport)
                self.assertEqual(sport.get_text(strip=True), 'California Boxing')
                self.assertEqual(page.select_one('.story-prose blockquote').get_text(strip=True), '“A quote.”')
                self.assertEqual(page.select_one('.story-dateline time')['datetime'], '2026-12-03')
                self.assertEqual(page.select_one('[data-share-path]')['data-share-path'], path)
                listing = BeautifulSoup(self.other.get('/regional/boxing', base_url=self.base).data, 'html.parser')
                story_link = listing.select_one('#amateur-boxing').find('a', href=path)
                self.assertIsNotNone(story_link)
                card = story_link.find_parent('article', class_='regional-story-card')
                self.assertEqual(card.select_one('.story-card-event a').get_text(strip=True), 'War in the Bay 2')

    def test_fighter_link_is_single_use_and_confers_only_interview_access(self):
        self.login_owner(self.owner_key)
        response = self.owner.post(self.invite_action, base_url=self.base, follow_redirects=True,
                                   data={'csrf': self.csrf(self.owner, self.desk), 'fighters': '0'})
        desk = BeautifulSoup(response.data, 'html.parser')
        invite = urlsplit(desk.find('a', string='Open fighter view')['href'])
        self.assertEqual(invite.netloc, 'hotdogfighting.com')
        started = self.other.post(invite.path, base_url=self.base,
                                  data={'csrf': self.csrf(self.other, invite.path), 'consent': 'yes'})
        self.assertEqual(started.location, '/interview')
        self.assertEqual(self.owner.get(invite.path, base_url=self.base).status_code, 410)
        self.assertEqual(self.other.get(self.desk, base_url=self.base).location, self.login)
        self.assertEqual(self.other.get('/amateur/events/battle-at-the-hive-5/interviews/0',
                                        base_url=self.base).status_code, 404)

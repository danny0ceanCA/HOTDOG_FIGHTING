from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hmac
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from interview_preview import create_preview_app, interview_article_key
from interview_storage import FighterBrief, Interview
from local_interview_store import LocalInterviewStore


class DurableLocalDeskTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    pair = ('Jayden Allanach', 'Ryan Harwell')

    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.private = path / 'private.sqlite3'
        self.news = path / 'news.db'
        self.enterContext(patch('interview_preview.settings', return_value=('', '')))
        self.enterContext(patch('interview_preview.preview_storage_settings',
                                side_effect=AssertionError('durable local desk opened remote settings')))

    def launch(self):
        return create_preview_app(self.news, local_interview_db=self.private)

    def test_coach_invite_survives_restart_and_replacement_only_rotates_the_coach_link(self):
        app = self.launch()
        owner = app.test_client()
        with owner.session_transaction() as auth:
            auth.update(interview_owner=int(time()) + 300, csrf='owner-csrf')
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card(self.slug, write=True) as entries:
            entries[self.pair] = Interview(*self.pair)
            fighter_nonce = entries[self.pair].nonce
        desk = '/interview-desk?event=' + self.slug
        def roster_row(client):
            page = BeautifulSoup(client.get(desk).data, 'html.parser')
            return page.select_one('[data-fighter-row][data-name="Jayden Allanach"]')

        form = roster_row(owner).select_one('.dr-coach-form form')
        fields = {el['name']: el['value'] for el in form.select('input[type=hidden]')}
        self.assertIn(owner.post(form['action'], data=dict(fields, name='Coach Larkin')).status_code, (302, 303))
        restarted = self.launch()
        signed_in = restarted.test_client()
        cookie = app.config['SESSION_COOKIE_NAME']
        signed_in.set_cookie(cookie, owner.get_cookie(cookie).value)
        row = roster_row(signed_in)
        path = urlsplit(row.select_one('a[href*="/coach/"]')['href']).path
        guest = restarted.test_client()
        self.assertIn(b'Coach Larkin', guest.get(path).data)
        coach_box = row.select_one('[id^="coach-"]:has(form[action$="/manage-invite"])')
        action = coach_box.select_one('form[action$="/manage-invite"]')
        controls = {el['name']: el['value'] for el in action.select('input[type=hidden]')}
        self.assertIn(signed_in.post(action['action'], data=dict(controls, action='replace')).status_code, (302, 303))
        fresh = urlsplit(roster_row(signed_in).select_one('a[href*="/coach/"]')['href']).path
        self.assertNotEqual(path, fresh)
        self.assertEqual(guest.get(fresh).status_code, 200)
        self.assertIn(guest.get(path).status_code, (404, 410))
        with store.card(self.slug) as entries:
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[self.pair].nonce, fighter_nonce)

    def test_submitted_call_is_closed_after_restart_without_touching_legacy_sessions(self):
        with patch('interview_preview.settings', return_value=('test', '')):
            app = self.launch()
            store = LocalInterviewStore(self.private, COVERAGE)
            current = Interview(*self.pair, status='In progress', voice_session_id='confirmed-session',
                                voice_start_requested=True, voice_hangup_at=time() + 300)
            with store.card(self.slug, write=True) as entries:
                entries[self.pair] = current
                entries[self.pair[::-1]] = Interview(*self.pair[::-1], status='In progress',
                                                      voice_session_id='legacy-without-deadline')
            guest = app.test_client()
            with guest.session_transaction() as auth:
                auth.update(fighter_interview=[self.slug, *self.pair, current.nonce], csrf='guest-token')
            response = guest.post('/interview', data=dict(csrf='guest-token',
                                  transcript=json.dumps([['Fighter', 'Thanks for having me.']])))
            self.assertEqual(response.location, '/interview/thanks')
            restarted = self.launch()
            with patch('interview_preview.hang_up', return_value=True) as end:
                restarted.extensions['end_overdue_voice_sessions']()
                restarted.extensions['end_overdue_voice_sessions']()
            end.assert_called_once_with('test', 'confirmed-session')
            with store.card(self.slug) as entries:
                self.assertIsNone(entries[self.pair].voice_hangup_at)
                self.assertEqual(entries[self.pair].status, 'Draft ready')

    def test_invite_session_transcript_draft_and_publication_survive_restarts(self):
        app = self.launch()
        owner = app.test_client()
        with owner.session_transaction() as auth:
            auth.update(interview_owner=int(time()) + 300, csrf='owner-csrf')
        desk = '/interview-desk'
        response = owner.post(f'{desk}/{self.slug}/invites', data={'csrf':'owner-csrf','fighters':'0'},
                              follow_redirects=True)
        page = BeautifulSoup(response.data, 'html.parser')
        self.assertIn('Local SQLite', page.get_text())
        invite = urlsplit(page.find('a', string='Open fighter view')['href']).path
        cookie_name = app.config['SESSION_COOKIE_NAME']
        owner_cookie = owner.get_cookie(cookie_name).value

        restarted = self.launch()
        self.assertEqual(app.secret_key, restarted.secret_key)
        owner = restarted.test_client()
        owner.set_cookie(cookie_name, owner_cookie)
        self.assertEqual(owner.get(desk).status_code, 200)
        visitor = restarted.test_client()
        invite_page = BeautifulSoup(visitor.get(invite).data, 'html.parser')
        csrf = invite_page.select_one('[name=csrf]')['value']
        self.assertEqual(visitor.post(invite, data={'csrf':csrf, 'consent':'yes'}).status_code, 302)
        self.assertEqual(visitor.get(invite).status_code, 410)
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card(self.slug, write=True) as records:
            records[self.pair].voice_session_id = 'test-connection'
        turns = [['Interviewer', 'What changed?'], ['Fighter', 'I have a new coach.']]
        self.assertEqual(visitor.post('/interview', data={'csrf':csrf, 'transcript':json.dumps(turns)}).status_code, 302)

        final = self.launch()
        owner = final.test_client()
        owner.set_cookie(cookie_name, owner_cookie)
        self.assertIn(b'Draft ready', owner.get(desk).data)
        with store.card(self.slug, write=True) as records:
            item = records[self.pair]
            self.assertEqual(item.transcript, turns)
            self.assertIn(turns[1][1], item.body)
            self.assertEqual(item.status, 'Draft ready')
            key = interview_article_key(item)
            item.status, item.published_at = 'Published', '2026-12-01T18:00:00+00:00'
        article_path = f'/regional/events/{self.slug}/interviews/{key}'
        shared = BeautifulSoup(final.test_client().get(article_path).data, 'html.parser')
        link = shared.select_one('[data-share-path] a')
        self.assertEqual(urlsplit(link['href']).netloc, 'localhost')
        self.assertEqual(urlsplit(link['href']).path, article_path)
        self.assertIn('Local preview link', link.get_text())

    def test_stale_brief_and_concurrent_invite_checks_work_across_store_instances(self):
        store = LocalInterviewStore(self.private, COVERAGE)
        other = LocalInterviewStore(self.private, COVERAGE)
        name, opponent = self.pair
        initial = store.brief_records(self.slug)[name]
        replacement = FighterBrief(opponent, 'Checked brief', date(2026, 12, 1))
        self.assertTrue(other.replace_brief(self.slug, name, initial, replacement))
        self.assertFalse(store.replace_brief(self.slug, name, initial, initial))
        self.assertEqual(store.submit_briefs(self.slug, {name:replacement}), 0)
        self.assertEqual(store.submit_briefs(self.slug, {name:FighterBrief(opponent, 'Older', date(2026, 11, 1))}), 0)
        self.assertEqual(store.brief_records(self.slug)[name], replacement)
        self.assertEqual(other.briefs(self.slug, {name:'Changed opponent'}), {})

        def claim_slot(number):
            with (store if number % 2 else other).card(self.slug, write=True) as entries:
                if len(entries) >= 2:
                    return False
                pair = ('Fighter ' + str(number), 'Opponent')
                entries[pair] = Interview(*pair)
                return True
        with ThreadPoolExecutor(max_workers=4) as workers:
            self.assertEqual(sum(workers.map(claim_slot, range(8))), 2)
        with self.assertRaises(ValueError):
            with store.card(self.slug, write=True) as entries:
                entries[self.pair] = Interview(*self.pair)
                raise ValueError('cancel transaction')
        with other.card(self.slug) as entries:
            self.assertEqual(len(entries), 2)

    def test_multiple_promoter_links_survive_concurrent_creation_and_restart(self):
        app = self.launch()
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card(self.slug, write=True) as entries:
            old = Interview('Original Promoter', '', interview_kind='promoter', interview_minutes=7)
            entries[old.fighter, ''] = old
        signature = hmac.new(app.secret_key.encode(), json.dumps([self.slug, old.fighter, '', old.nonce]).encode(),
                             'sha256').hexdigest()
        old_path = f'/interview-invite/{self.slug}/promoter/{signature}'

        def invite(name):
            owner = app.test_client()
            with owner.session_transaction() as auth:
                auth.update(interview_owner=int(time()) + 300, csrf='owner-csrf')
            return owner.post(f'/interview-desk/{self.slug}/promoter-invite',
                              data=dict(csrf='owner-csrf', name=name)).status_code

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(invite, ['Second Promoter', ' second  PROMOTER ', 'Another Person',
                                             'original promoter']))
        self.assertEqual(results, [302] * 4)
        fresh = self.launch()
        owner = fresh.test_client()
        with owner.session_transaction() as auth:
            auth.update(interview_owner=int(time()) + 300)
        desk = BeautifulSoup(owner.get('/interview-desk', query_string={'event': self.slug}).data, 'html.parser')
        rows = desk.select('#promoter-interview section')
        self.assertEqual(len(rows), 3)
        visitor = fresh.test_client()
        for row in rows:
            name = row.h3.get_text(strip=True)
            path = urlsplit(row.a['href']).path
            consent = BeautifulSoup(visitor.get(path).data, 'html.parser')
            self.assertEqual(consent.h2.get_text(strip=True), name)
            if name == old.fighter:
                self.assertEqual(path, old_path)
                self.assertIn('7 minutes', consent.get_text())

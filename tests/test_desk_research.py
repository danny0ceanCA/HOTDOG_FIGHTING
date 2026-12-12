from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from werkzeug.security import generate_password_hash

from amateur_coverage import COVERAGE
from app import create_app
from interview_preview import create_preview_app, register_interview_desk
from interview_storage import FighterBrief, Interview, InterviewStore


class DeskResearchTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    desk = '/interview-desk?event=' + slug
    root = '/interview-desk/' + slug
    pair = ('Jayden Allanach', 'Ryan Harwell')

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('', '')):
            self.app = create_preview_app(Path(folder) / 'regional.db', database_url='')
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session.update(interview_owner=int(time()) + 600, csrf='owner-csrf')
        self.fields = dict(background='Verified opening matchup.', questions=['What changed in camp?'],
                           sources=['https://example.com/card'], verified_on=(date.today()-timedelta(days=1)).isoformat())

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser')

    def test_owner_research_is_card_scoped_and_body_is_private(self):
        research = self.root + '/research'
        response = self.client.get(research)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertNotIn(b'analytics.js', response.data)
        self.assertIn(b'Fighter: Jayden Allanach | Opponent: Ryan Harwell', response.data)
        guest = self.app.test_client()
        with guest.session_transaction() as session:
            session.update(csrf='other', brief_upload_scope='dot-only')
        self.assertEqual(guest.get(research).status_code, 403)

        matched = dict(self.fields, fighter=self.pair[0], opponent=self.pair[1])
        skipped = dict(self.fields, fighter='Another name', opponent=self.pair[1])
        payload = dict(event='other-card', briefs=[matched, skipped])
        def submit(csrf):
            return self.client.post(research, data={'csrf': csrf, 'briefs': json.dumps(payload)})
        self.assertEqual(submit('bad-csrf').status_code, 400)
        self.assertEqual(submit('owner-csrf').status_code, 422)
        payload['event'] = self.slug
        self.assertEqual(submit('owner-csrf').status_code, 303)
        self.assertIn('Verified opening matchup.', self.store.briefs(self.slug)[self.pair[0]])
        self.assertNotIn('Another name', self.store.briefs(self.slug))

    def test_brief_correction_retains_concurrent_work_and_recovers_input(self):
        fighter, opponent = self.pair
        path = self.root + '/fighters/0/brief'
        version = self.page(path).select_one('[name=version]')['value']
        fields = dict(self.fields, csrf='owner-csrf', version=version, questions=self.fields['questions'][0],
                      sources=self.fields['sources'][0])
        response = self.client.post(path, data=dict(fields, sources='source unavailable'))
        self.assertEqual(response.status_code, 422)
        self.assertIn(fields['background'].encode(), response.data)
        self.assertEqual(self.client.post(path, data=fields).status_code, 303)
        edited = self.page(path)
        self.assertEqual(edited.select_one('[name=background]').text, self.fields['background'])
        self.assertEqual(edited.select_one('[name=sources]').text, self.fields['sources'][0])
        self.assertEqual(self.client.post(path, data=dict(fields, background='Stale edit')).status_code, 409)
        self.assertNotIn('Stale edit', self.store.briefs(self.slug)[fighter])
        self.assertEqual(self.client.get(path + '?fighter=Another').status_code, 409)
        previous = self.store.brief_records(self.slug)[fighter]
        self.store.submit_briefs(self.slug, {fighter: FighterBrief(opponent, 'New Dot version', date.today())})
        self.assertFalse(self.store.replace_brief(self.slug, fighter, previous, previous))
        self.assertEqual(self.store.briefs(self.slug)[fighter], 'New Dot version')

    def test_replace_at_capacity_and_revoke_with_stale_receipt(self):
        pairs = [pair for a,b,_,_ in COVERAGE[self.slug]['bouts'] for pair in ((a,b),(b,a))]
        with self.store.card(self.slug, write=True) as entries:
            entries.update((pair, Interview(*pair)) for pair in pairs[:6])
        def invite_form():
            row = self.page(self.desk).select_one('#fighter-0')
            form = row.select_one('.dr-manage-invite form')
            data = {field['name']:field['value'] for field in form.select('input')}
            invite = row.find('a', string='Open fighter view')
            return data, urlsplit(invite['href']).path

        data, old_url = invite_form()
        path = self.root + '/manage-invite'
        self.assertEqual(self.client.post(path, data=dict(data, action='replace')).status_code, 303)
        replacement, new_url = invite_form()
        self.assertNotEqual(old_url, new_url)
        self.assertEqual(self.client.get(old_url).status_code, 404)
        self.assertEqual(self.client.get(new_url).status_code, 200)
        self.assertEqual(self.client.post(path, data=dict(data, action='revoke')).status_code, 409)
        self.assertEqual(self.client.post(path, data=dict(replacement, action='revoke')).status_code, 303)
        self.assertEqual(self.client.get(new_url).status_code, 410)
        with self.store.card(self.slug) as entries:
            self.assertEqual(sum(not item.expired for item in entries.values()), 5)
        self.assertIn('Invite revoked', self.page(self.desk).select_one('#fighter-0').get_text())

    def test_owner_can_correct_existing_background_without_claiming_verification(self):
        path = self.root + '/fighters/0/brief'
        version = self.page(path).select_one('[name=version]')['value']
        response = self.client.post(path, data=dict(csrf='owner-csrf', version=version,
                                                    background='Ask which gym the fighter currently represents.'))
        self.assertEqual(response.status_code, 303)
        updated = self.store.brief_records(self.slug)[self.pair[0]]
        self.assertIsNone(updated.verified_on)
        self.assertEqual(updated.text, 'Ask which gym the fighter currently represents.')

    def test_named_staff_can_read_and_edit_matchup_brief_in_production_desk(self):
        staff_hash = generate_password_hash('test staff credential', method='scrypt')
        production = create_app(Path(self.enterContext(TemporaryDirectory())) / 'production.db',
                                discussion_database_url='')
        production.secret_key = 'test only'
        with patch('interview_preview.configured_staff', return_value={'aiden': staff_hash}):
            register_interview_desk(production, '', sha256(b'unused owner credential').hexdigest())
        aiden = production.test_client()
        login = '/interview-desk/login'
        token = BeautifulSoup(aiden.get(login).data, 'html.parser').select_one('[name=csrf]')['value']
        self.assertEqual(aiden.post(login, data={'csrf': token, 'username': 'aiden',
                                                'passcode': 'test staff credential'}).status_code, 302)
        workspace = BeautifulSoup(aiden.get(self.desk).data, 'html.parser')
        edit = workspace.select_one('#fighter-0').find('a', string='Edit brief')['href']
        self.assertEqual(production.test_client().get(edit).status_code, 403)
        editor = aiden.get(edit)
        self.assertEqual(editor.headers['Cache-Control'], 'no-store')
        form = BeautifulSoup(editor.data, 'html.parser')
        fields = {key: form.select_one(f'[name={key}]')['value'] for key in ('csrf', 'version')}
        fields['background'] = 'Verified opponent-specific editing exercise.'
        self.assertEqual(aiden.post(edit, data=fields).status_code, 303)
        self.assertEqual(self.store.briefs(self.slug)[self.pair[0]], fields['background'])

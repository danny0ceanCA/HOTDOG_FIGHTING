import json
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from werkzeug.security import generate_password_hash

from amateur_coverage import COVERAGE
from amateur_events import PACIFIC
from interview_preview import create_preview_app, DEMO_PASSCODE
from interview_storage import FighterBrief
from local_interview_store import LocalInterviewStore
from nationwide import save_scan
from nationwide_store import NationwideStore, OUTREACH_FOLLOW_UP_SECONDS


class DeskRecordsTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.password = 'Independent test credential'
        self.enterContext(patch.dict('os.environ', {
            'INTERVIEW_DESK_STAFF': json.dumps({'aiden': generate_password_hash(self.password, method='scrypt')}),
        }))
        self.app = create_preview_app(self.path, database_url='')
        self.client = self.app.test_client()

    def sign_in(self, username, password):
        path = '/interview-desk/login?next=records'
        page = BeautifulSoup(self.client.get(path).data, 'html.parser')
        token = page.select_one('[name=csrf]')['value']
        return self.client.post(path, data={'csrf': token, 'username': username, 'passcode': password})

    def test_named_staff_uses_full_desk_and_the_private_records_tab(self):
        self.assertTrue(self.client.get('/interview-desk/records').location.endswith('?next=records'))
        self.assertEqual(self.sign_in('aiden', DEMO_PASSCODE).status_code, 401)
        self.assertEqual(self.sign_in('Aiden', self.password).location, '/interview-desk/records')
        for path in ('/interview-desk', '/interview-desk/analytics', '/interview-desk/spotlight',
                     '/interview-desk/battle-at-the-hive-5/articles'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        page = BeautifulSoup(self.client.get('/interview-desk/records?tab=events&state=ca&q=at+the+hive').data,
                             'html.parser')
        rows = page.select('.desk-record-table tbody tr')
        self.assertTrue(rows)
        self.assertTrue(all('California' in row.get_text() for row in rows))
        self.assertTrue(any('Battle at the Hive 5' in row.get_text() for row in rows))
        self.assertIn('Published', self.client.get('/interview-desk/records?tab=coverage').get_data(as_text=True))
        self.assertEqual(self.client.get('/interview-desk/records?tab=promoters').status_code, 200)

    def test_revoked_staff_cookie_loses_access_and_owner_still_signs_in(self):
        self.assertEqual(self.sign_in('aiden', self.password).status_code, 302)
        cookie = self.client.get_cookie(self.app.config['SESSION_COOKIE_NAME'])
        with patch.dict('os.environ', {'INTERVIEW_DESK_STAFF': '{}'}):
            revoked = create_preview_app(self.path, database_url='')
        revoked.secret_key = self.app.secret_key
        self.client = revoked.test_client()
        self.client.set_cookie(cookie.key, cookie.value, domain=cookie.domain)
        self.assertTrue(self.client.get('/interview-desk/records').location.endswith('?next=records'))
        self.assertEqual(self.sign_in('', DEMO_PASSCODE).location, '/interview-desk/records')

    def test_outreach_workspace_tracks_contact_through_reply(self):
        slug = 'outreach-test'
        route = '/interview-desk/outreach/' + slug
        now = int(time())
        store = NationwideStore(self.path.with_name('outreach.db'), sqlite=True)
        store.initialize()
        save_scan(store, 'test', {slug: dict(name='Example Invitational', date='2099-02-10',
                  state='nv', category='mma', venue='Example Hall', source='Official promoter',
                  url='https://example.org/event', organizer_email='promoter@example.org')}, now)
        self.app.extensions['nationwide'] = store
        self.assertEqual(self.client.get(route).status_code, 302)
        self.sign_in('Aiden', self.password)
        for path in ('/interview-desk', '/interview-desk/events', '/interview-desk/promoters',
                     '/interview-desk/coverage'):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertIn(b'promoter@example.org', self.client.get('/interview-desk/promoters?state=nv').data)
        legacy = self.client.get('/interview-desk/outreach?state=ca&stage=Ready')
        self.assertEqual(legacy.status_code, 302)
        self.assertEqual(legacy.location, '/interview-desk/events?state=ca&stage=Ready')
        self.assertNotIn(b'Example Invitational', self.client.get(legacy.location).data)
        response = self.client.get(route)
        token = BeautifulSoup(response.data, 'html.parser').select_one('[name=csrf]')['value']
        self.assertIn(b'utm_campaign=regional_outreach', response.data)
        self.assertEqual(self.client.post(route, data={'action': 'claim', 'csrf': 'bad'}).status_code, 400)

        def record(action, **fields):
            result = self.client.post(route, data={'action': action, 'csrf': token, **fields})
            self.assertEqual(result.status_code, 303)
            return self.client.get(result.location).data

        with patch('desk_outreach.time', return_value=now):
            self.assertIn(b'Mark email sent', record('claim'))
            self.assertIn(b'Follow-up due', record('sent'))
        with patch('desk_outreach.time', return_value=now + OUTREACH_FOLLOW_UP_SECONDS):
            self.assertIn(b'Mark follow-up sent', self.client.get(route).data)
            self.assertNotIn(b'Mark follow-up sent', record('followup'))
            self.assertIn(b'Lineup confirmed', record('reply', note='Lineup confirmed'))
        self.assertEqual(store.mark_followed_up(slug, now + 2 * OUTREACH_FOLLOW_UP_SECONDS), 0)
        self.assertNotIn(b'Lineup confirmed', self.client.get('/regional/events/' + slug).data)

    def test_analytics_reuses_nationwide_data_across_cards(self):
        self.assertEqual(self.sign_in('aiden', self.password).status_code, 302)

        class NationwideSnapshot:
            def cards(self):
                return {}

            def lineups(self):
                return {}

            def articles(self):
                return {}

        with patch.dict(self.app.extensions, {'nationwide': NationwideSnapshot()}):
            response = self.client.get('/interview-desk/analytics')
        self.assertEqual(response.status_code, 200)

    def test_events_combines_calendar_records_with_outreach(self):
        self.sign_in('Aiden', self.password)
        store = NationwideStore(self.path.with_name('outreach.db'), sqlite=True)
        store.initialize()
        today = datetime.now(PACIFIC).date()
        event = dict(date=(today + timedelta(days=14)).isoformat(), state='nv', category='mma',
                     venue='Example Hall', source='Official promoter', url='https://example.org/event')
        save_scan(store, 'test', {
            'ready': dict(event, name='Ready Card', organizer_email='promoter@example.org'),
            'missing': dict(event, name='Missing Contact Card'),
            'cancelled': dict(event, name='Cancelled Card', calendar_visible=False),
            'past': dict(event, name='Past Card', date=(today - timedelta(days=2)).isoformat()),
            'other-state': dict(event, name='Other State Card', state='wa'),
        }, int(time()))
        self.app.extensions['nationwide'] = store
        route = '/interview-desk/events'
        page = BeautifulSoup(self.client.get(route + '?state=nv&status=Upcoming&sport=mma').data, 'html.parser')
        all_rows = page.select('.desk-record-table tbody tr')
        rows = {row.a.get_text(strip=True): row for row in all_rows}
        self.assertTrue({'Cancelled Card', 'Past Card', 'Other State Card'}.isdisjoint(
            rows))
        ready = rows['Ready Card']
        missing = rows['Missing Contact Card']
        self.assertEqual(ready.a['href'], route + '/ready')
        self.assertEqual(ready.select_one('.work-badge')['href'], '/interview-desk/outreach/ready')
        self.assertIn('promoter@example.org', ready.get_text())
        self.assertIn('Needs contact', missing.get_text())
        self.assertEqual(missing.a['href'], route + '/missing')
        self.assertIsNone(page.select_one('.ld-workspace-nav a[href="/interview-desk/outreach"]'))
        filtered = self.client.get(route + '?stage=Needs+contact&state=nv&q=Missing')
        self.assertIn(b'Missing Contact Card', filtered.data)
        self.assertNotIn(b'Ready Card', filtered.data)

    def test_promoter_state_filter_and_missing_email_coverage(self):
        self.sign_in('Aiden', self.password)
        route = '/interview-desk/promoters'
        preview = BeautifulSoup(self.client.get(route + '?state=wy').data, 'html.parser')
        self.assertEqual(len(preview.select('select[name=state] option')), 51)
        self.assertEqual(preview.select_one('select[name=state] option[selected]')['value'], 'wy')
        self.assertIn('preview uses local data', preview.get_text())

        store = NationwideStore(self.path.with_name('contacts.db'), sqlite=True)
        store.initialize()
        event = dict(date='2099-02-10', state='wy', category='mma', venue='Example Hall',
                     source='Official promoter', url='https://example.org/event')
        save_scan(store, 'test', {
            'has-email': dict(event, name='Known Contact Card', organizer_email='promoter@example.org'),
            'needs-email': dict(event, name='Missing Contact Card'),
            'cancelled': dict(event, name='Cancelled Card', calendar_visible=False),
            'past': dict(event, name='Past Card', date='2000-01-01'),
            'other-state': dict(event, name='Different State Card', state='hi',
                                organizer_email='different@example.org'),
        }, int(time()))
        self.app.extensions['nationwide'] = store
        directory = BeautifulSoup(self.client.get(route + '?state=WY').data, 'html.parser')
        self.assertIn('1 of 2 upcoming cards in Wyoming', directory.get_text(' ', strip=True))
        self.assertIn('promoter@example.org', directory.get_text())
        self.assertNotIn('different@example.org', directory.get_text())
        gaps_link = directory.select_one('a[href*="contacts=missing"]')
        self.assertIsNotNone(gaps_link)
        gaps = BeautifulSoup(self.client.get(gaps_link['href']).data, 'html.parser')
        rows = gaps.select('.desk-record-table tbody tr')
        self.assertEqual(len(rows), 1)
        self.assertIn('Missing Contact Card', rows[0].get_text())
        self.assertEqual(rows[0].find('a')['href'], '/interview-desk/events/needs-email')

    def test_upcoming_fighters_link_to_the_correct_invite_and_show_status(self):
        private = self.path.with_name('interviews.db')
        self.app = create_preview_app(self.path, database_url='', local_interview_db=private)
        self.client = self.app.test_client()
        route = '/interview-desk/fighters'
        self.assertTrue(self.client.get(route).location.endswith('?next=fighters'))
        self.sign_in('Aiden', self.password)
        store = NationwideStore(self.path.with_name('fighters.db'), sqlite=True)
        store.initialize()
        stamp = int(time())
        card = dict(date='2099-02-10', state='nv', category='boxing', venue='Example Hall',
                    source='Official promoter', url='https://example.org/event')
        save_scan(store, 'test', {'next-card': dict(card, name='Next Card'),
                                  'old-card': dict(card, name='Old Card', date='2000-02-10'),
                                  'other-card': dict(card, name='Other Card', state='ca')}, stamp)
        lineups = {'next-card': [('Avery Red', 'Jordan Blue'), ('Casey Open', 'TBD')],
                   'old-card': [('Old Red', 'Old Blue')],
                   'other-card': [('Other Red', 'Other Blue')]}
        with store.transaction(write=True) as db:
            for slug, pairs in lineups.items():
                fingerprint = db('SELECT fingerprint FROM nationwide_cards WHERE slug=?', (slug,)).fetchone()[0]
                bouts = [dict(number=number, red=red, blue=blue, details='') for number, (red, blue) in enumerate(pairs, 1)]
                db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)', (slug, fingerprint, json.dumps(bouts), stamp))
        self.app.extensions['nationwide'] = store
        LocalInterviewStore(private, COVERAGE).submit_briefs('next-card', {
            'Avery Red': FighterBrief('Jordan Blue', 'Verified camp notes for Avery.', date(2026, 12, 10)),
            'Jordan Blue': FighterBrief('Former Opponent', 'Old opponent context.', date(2026, 12, 10)),
        })
        filtered = route + '?state=nv&sport=boxing&card=next-card'
        response = self.client.get(filtered)
        self.assertIn('no-store', response.headers['Cache-Control'])
        directory = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual([row.th.a.string for row in directory.select('tbody tr[data-fighter-row]')], ['Avery Red', 'Jordan Blue'])
        self.assertEqual([th.get_text(strip=True) for th in directory.select('.work-fighter-table thead th')],
                         ['Fighter', 'Card', 'State', 'Interview', 'Outreach'])
        self.assertEqual([cell.get_text(' ', strip=True) for cell in directory.select('td.fighter-card-state')],
                         ['State Nevada', 'State Nevada'])
        self.assertEqual(directory.select_one('.work-brief-row td')['colspan'], '5')
        self.assertIn('2 fighter entries on 1 card', directory.get_text(' ', strip=True))
        self.assertIn('Verified camp notes for Avery.', directory.select_one('.work-brief-row').get_text())
        self.assertNotIn('Old opponent context.', directory.get_text())
        brief_only = BeautifulSoup(self.client.get(filtered + '&brief=loaded').data, 'html.parser')
        self.assertEqual([row.th.a.string for row in brief_only.select('tbody tr[data-fighter-row]')], ['Avery Red'])
        missing_brief = BeautifulSoup(self.client.get(filtered + '&brief=missing').data, 'html.parser')
        self.assertEqual([row.th.a.string for row in missing_brief.select('tbody tr[data-fighter-row]')], ['Jordan Blue'])
        self.assertNotIn(b'Avery Red', self.client.get(filtered + '&days=7').data)
        direct = self.client.get(directory.find('a', string='Avery Red')['href'])
        slot = direct.location.split('#fighter-')[1]
        card_page = BeautifulSoup(self.client.get(direct.location).data, 'html.parser')
        form = card_page.select_one('#bulk-invites')
        self.assertEqual(card_page.select_one(f'[id="fighter-{slot}"]')['data-name'], 'Avery Red')
        self.client.post(form['action'], data={'csrf': form.select_one('[name=csrf]')['value'],
                         'fighters': slot, f'pair-{slot}': card_page.select_one(f'[name="pair-{slot}"]')['value']})
        invited = self.client.get(filtered + '&stage=invited')
        self.assertIn(b'Avery Red', invited.data)
        self.assertIn(b'1 fighter entry on 1 card', invited.data)
        available = BeautifulSoup(self.client.get(filtered + '&stage=available').data, 'html.parser')
        self.assertEqual([row.th.a.string for row in available.select('tbody tr[data-fighter-row]')], ['Jordan Blue'])
        stale = self.client.get('/interview-desk/events/next-card?matchup=stale')
        self.assertTrue(stale.location.endswith('#fighters'))

        outreach = directory.find('a', attrs={'aria-label': 'Outreach for Avery Red'})['href']
        self.assertEqual(self.app.test_client().get(outreach).status_code, 302)
        panel = BeautifulSoup(self.client.get(outreach).data, 'html.parser')
        self.assertIn('Verified camp notes for Avery.', panel.select_one('#fighter-brief').get_text())
        self.assertIn('Verified', panel.select_one('#fighter-brief time').parent.get_text())
        editor_url = panel.select_one('#fighter-brief').find('a', string='Edit brief')['href']
        editor = BeautifulSoup(self.client.get(editor_url).data, 'html.parser')
        edit_fields = {key: editor.select_one(f'[name={key}]')['value'] for key in ('csrf', 'version')}
        edit_fields['background'] = 'Updated camp notes from Aiden.'
        updated_brief = self.client.post(editor_url, data=edit_fields)
        self.assertEqual(updated_brief.status_code, 303)
        self.assertEqual(updated_brief.location, outreach + '#fighter-brief')
        self.assertIn(b'Updated camp notes from Aiden.', self.client.get(outreach).data)
        self.assertNotIn('Verified camp notes for Avery.', panel.select_one('#fighter-questions').get_text())
        other_outreach = directory.find('a', attrs={'aria-label': 'Outreach for Jordan Blue'})['href']
        other_panel = self.client.get(other_outreach)
        self.assertIn(b'No fighter brief is saved for this matchup', other_panel.data)
        self.assertNotIn(b'Old opponent context.', other_panel.data)
        self.assertIn('Would you answer a few questions', panel.select_one('#fighter-questions').get_text())
        self.assertNotIn('/interview-invite/', panel.select_one('#fighter-voice-draft').get_text())
        response_text = 'First answer.\n\nSecond answer <in my own words>.'
        fields = dict(csrf=panel.select_one('[name=csrf]')['value'], revision='0', channel='instagram',
                      destination='@avery.red', stage='replied', notes='Interview by DM',
                      questions='What are you working on in camp?', answers=response_text)
        invalid = self.client.post(outreach, data=dict(fields, destination='javascript:alert(1)'))
        self.assertEqual(invalid.status_code, 400)
        self.assertIn('First answer.', invalid.get_data(as_text=True))
        saved = self.client.post(outreach, data=fields)
        self.assertEqual(saved.status_code, 303)
        saved_panel = BeautifulSoup(self.client.get(saved.location).data, 'html.parser')
        self.assertEqual(saved_panel.select_one('#fighter-answers').get_text().removeprefix('\n'), response_text)
        self.assertIsNotNone(saved_panel.find('a', href='https://www.instagram.com/avery.red/'))
        stale_save = self.client.post(outreach, data=dict(fields, answers='Unsaved follow-up'))
        self.assertEqual(stale_save.status_code, 409)
        self.assertIn(b'Unsaved follow-up', stale_save.data)
        written = self.client.get(filtered + '&outreach=written')
        self.assertIn(b'Avery Red', written.data)
        self.assertIn(b'Written reply saved', written.data)
        self.assertNotIn(b'Jordan Blue</a>', written.data)
        self.assertNotIn(b'First answer.', written.data)

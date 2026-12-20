from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from app import create_app
from interview_preview import create_preview_app


class DeskCardControlsTests(TestCase):
    boxing = 'boxing-692278'

    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.app = create_preview_app(self.db, database_url='')
        self.owner = self.app.test_client()
        with self.owner.session_transaction() as session:
            session['interview_owner'] = time() + 600
            session['csrf'] = 'form'

    def create_card(self):
        path = '/interview-desk/events/new'
        page = self.owner.get(path)
        fields = dict(csrf='form', name='Local Invitational', venue='Oakland, CA', date='2026-12-15', sport='boxing',
                      url='https://club.example/events/invitational', source='Club', revision='0',
                      new_id=BeautifulSoup(page.data, 'html.parser').select_one('[name=new_id]')['value'])
        created = self.owner.post(path, data=fields)
        self.assertEqual(created.status_code, 303)
        self.assertEqual(self.owner.post(path, data=fields).status_code, 409)
        return parse_qs(urlsplit(created.location).query)['event'][0]

    def test_create_and_correct_card_across_local_calendar_event_and_desk(self):
        slug = self.create_card()
        desk = self.owner.get('/interview-desk?event=' + slug)
        self.assertEqual(desk.status_code, 200)
        self.assertIn(b'no confirmed bout lineup yet', desk.data)
        self.assertIsNotNone(BeautifulSoup(desk.data, 'html.parser').find('a', href=f'/interview-desk/{slug}/lineup'))
        event_path = '/regional/events/' + slug
        calendar = self.owner.get('/regional/boxing')
        self.assertIn(event_path.encode(), calendar.data)
        self.assertIn(b'Local Invitational', self.owner.get(event_path).data)
        prod = create_app(self.db, discussion_database_url='').test_client()
        self.assertEqual(prod.get(event_path).status_code, 404)
        self.assertNotIn(event_path.encode(), prod.get('/regional/boxing').data)
        url = f'/interview-desk/{slug}/details'
        edit = dict(csrf='form', name='Updated Invitational', venue='Berkeley, CA', date='2026-12-16',
                    url='https://club.example/events/invitational', source='Club', revision='1')
        self.assertEqual(self.owner.post(url, data={**edit, 'url':'file:///wrong'}).status_code, 422)
        self.assertEqual(self.owner.post(url, data=edit).status_code, 303)
        self.assertEqual(self.owner.post(url, data=edit).status_code, 409)
        self.assertIn(b'Updated Invitational', self.owner.get(event_path).data)
        self.assertIn(b'Berkeley, CA', self.owner.get('/regional/boxing').data)
        hidden = {**edit, 'visibility': 'unlisted', 'revision': '2'}
        self.assertEqual(self.owner.post(url, data=hidden).status_code, 303)
        self.assertNotIn(event_path.encode(), self.owner.get('/regional/boxing').data)
        self.assertIn(b'2026-12-16', self.owner.get(event_path).data)
        self.assertIn(b'Updated Invitational', self.owner.get('/interview-desk?event=' + slug).data)
        self.assertEqual(self.owner.post(url, data={**edit, 'visibility':'listed', 'revision':'3'}).status_code, 303)
        self.assertIn(event_path.encode(), self.owner.get('/regional/boxing').data)

    def test_unlisting_source_card_keeps_direct_article_and_source_restore(self):
        slug = 'battle-at-the-hive-5'
        path = '/regional/events/' + slug
        edit_url = '/interview-desk/' + slug + '/details'
        fields = dict(csrf='form', name='Corrected event title', venue='Oakland, CA', date='2026-12-20',
                      url='https://camo.example/card', source='Promoter', revision='0', visibility='unlisted')
        self.assertEqual(self.owner.post(edit_url, data=fields).status_code, 303)
        self.assertNotIn(path.encode(), self.owner.get('/regional/mma').data)
        self.assertIn(b'Corrected event title', self.owner.get(path).data)
        self.assertEqual(self.owner.get(path + '/stories/first-time-fan').status_code, 200)
        self.assertEqual(self.owner.post(edit_url, data={'csrf':'form', 'action':'source','revision':'1'}).status_code, 303)
        self.assertIn(path.encode(),self.owner.get('/regional/mma').data)
        self.assertIn(b'2026-12-11', self.owner.get(path).data)
        self.assertNotIn(b'Corrected event title',self.owner.get(path).data)

    def test_local_edit_cannot_claim_to_replace_final_results(self):
        slug = 'battle-at-the-hive-5'
        path = f'/interview-desk/{slug}/lineup'
        result = self.owner.post(path, data=dict(csrf='form', revision=0, action='save',
                                                 lineup='Jayden Allanach | Replacement'))
        self.assertEqual(result.status_code, 409)
        self.assertIsNone(self.app.extensions['local_regional_cards'].lineup(slug))
        page = BeautifulSoup(self.owner.get(path).data, 'html.parser')
        self.assertIn('official results', page.get_text().lower())
        self.assertTrue(page.textarea.has_attr('readonly'))
        self.assertIsNone(page.select_one('button[value="save"]'))
        self.assertIn('Ryan Harwell | Jayden Allanach', page.textarea.text)

    def test_lineup_controls_are_private_and_survive_refresh_and_reordering(self):
        path = f'/interview-desk/{self.boxing}/lineup'
        desk = '/interview-desk?event=' + self.boxing
        guest = self.app.test_client()
        self.assertEqual(guest.get(path).status_code, 403)
        self.assertEqual(guest.post(path, data={'action':'save'}).status_code, 400)
        line = 'Corner One | Corner Two | 120 lb\nCorner Three | Corner Four | 135 lb'
        save = dict(csrf='form', action='save', revision='0', lineup=line)
        self.assertEqual(self.owner.post(path, data={**save, 'lineup':'One | One'}).status_code, 422)
        self.assertEqual(self.owner.post(path, data=save).status_code, 303)
        self.assertEqual(self.owner.post(path, data=save).status_code, 409)
        profile = BeautifulSoup(self.owner.get(desk).data,'html.parser').select_one('[data-name="Corner One"]')
        slot = profile.select_one('[name=fighters]')['value']
        invites = f'/interview-desk/{self.boxing}/invites'
        self.owner.post(invites, data=dict(csrf='form',fighters=slot))
        invite = BeautifulSoup(self.owner.get(desk).data,'html.parser').find('a',string='Open fighter view')['href']
        self.assertEqual(self.owner.post(path, data={**save, 'revision':'1','lineup':'\n'.join(reversed(line.splitlines()))}).status_code,303)
        self.assertIn(b'Corner One', guest.get(urlsplit(invite).path).data)
        profile = BeautifulSoup(self.owner.get(desk).data,'html.parser').select_one('[data-name="Corner One"]')
        self.assertEqual(profile['id'], 'fighter-' + slot)
        self.assertIn('Bout 2',profile.get_text())
        self.assertIn(b'Corner Two',self.owner.get('/regional/events/' + self.boxing).data)
        self.owner.post(path, data={**save,'revision':'2','lineup':'Corner Five | Corner Six'})
        self.assertEqual(guest.get(urlsplit(invite).path).status_code, 404)
        self.assertNotIn(b'For Corner Five only', self.owner.post(invites, data=dict(csrf='form', fighters=slot),
                                                               follow_redirects=True).data)
        self.owner.post(path, data={**save,'revision':'3','action':'source'})
        self.assertNotIn(b'Corner Five',self.owner.get('/regional/events/' + self.boxing).data)

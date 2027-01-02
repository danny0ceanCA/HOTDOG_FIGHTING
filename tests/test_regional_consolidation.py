from datetime import date, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import PACIFIC
from app import create_app
from nationwide import DAY, NationwideStore, claim, evidence_key, process_one, save_scan, scan
from regional_consolidation import (CHOSEN_FEW, CHOSEN_FEW_URL, EMPTY_CHOSEN_FEW,
                                    FIERCE_56, FURY_128, FURY_128_AMATEUR, FURY_SECTIONS,
                                    PROMOTER_PAGES, TICKETS, matching_show)
from regional_event_aliases import ALIASES_BY_EVENT, REGIONAL_EVENT_ALIASES
from regional_polls import matchup_for


class ConsolidationTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(self.folder / 'nationwide.db', sqlite=True)
        self.store.initialize()
        self.today = date(2027, 1, 1)
        self.now = int(datetime(2027, 1, 1, 11, tzinfo=PACIFIC).timestamp())
        self.enterContext(patch.dict('os.environ', OPENAI_API_KEY='', NATIONWIDE_AUTO_PUBLISH='0'))
        self.card = dict(state='tx', category='mma', date='2027-01-24', venue='Imagen Venues, Houston, TX',
                         name='Fury Fighting Championship 128', source='Combat Registry', url=FURY_SECTIONS[0])
        self.amateur = dict(self.card, name='Fury Amateur Series / FFC128', url=FURY_SECTIONS[1])

    def client(self):
        app = create_app(self.folder / 'news.db', discussion_database_url='')
        app.extensions['nationwide'] = self.store
        return app.test_client()

    def registry_scan(self, rows):
        with patch('nationwide.fetch_html', return_value=''), \
                patch('nationwide.registry_links', return_value=dict(enumerate(rows))), \
                patch('nationwide.registry_card', side_effect=lambda entry: entry), \
                patch('nationwide.time', return_value=self.now + 5):
            scan(self.store, today=self.today, only_source='combat-registry')

    def test_order_and_retries_never_replace_the_primary_with_its_secondary(self):
        for batch in ([self.amateur, self.card], [self.card, self.amateur], [self.amateur]):
            self.registry_scan(batch)
            self.assertEqual(set(self.store.cards()), {FURY_128})
            self.assertEqual(self.store.card(FURY_128)[1]['url'], FURY_SECTIONS[0])

    def test_legacy_rechecks_cannot_claim_an_alias_and_both_sheets_survive_outages(self):
        for slug, card, pair in [(FURY_128_AMATEUR, self.amateur, ('C Reed', 'D Blue')),
                                 (FURY_128, self.card, ('A Reed', 'B Blue'))]:
            save_scan(self.store, 'fixture', {slug: card}, self.now)
            with self.store.transaction(write=True) as db:
                db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)', (slug, evidence_key(card),
                   json.dumps([dict(red=pair[0], blue=pair[1], number=1, details='MMA')]), self.now))
        self.assertEqual([b['number'] for b in self.store.lineup(FURY_128)], [1, 2])
        self.assertEqual(self.store.lineups()[FURY_128], self.store.lineup(FURY_128))
        with patch('nationwide.fetch_html', side_effect=TimeoutError()):
            self.assertTrue(process_one(self.store, now=self.now))
        self.assertEqual(len(self.store.lineup(FURY_128)), 2)
        self.assertIsNone(claim(self.store, self.now, self.today))
        header = '''<table><tr><th>Location:</th><td>Houston, Texas United States</td></tr>
            <tr><th>Date/Time:</th><td>January 24, 2027 1:00 PM +00:00</td></tr></table>'''
        pro = header + '''<div class="event--basic-fight"><a href="/fighters/a">A Reed</a>
            <a href="/fighters/b">B Blue</a></div>'''
        am = pro.replace('A Reed', 'E Reed').replace('B Blue', 'F Blue')
        with patch('nationwide.fetch_html', side_effect=[pro, am]):
            self.assertTrue(process_one(self.store, now=self.now + DAY))
        self.assertEqual([b['red'] for b in self.store.lineup(FURY_128)], ['A Reed', 'E Reed'])
        self.assertEqual(self.store.lineups()[FURY_128], self.store.lineup(FURY_128))
        # The retired snapshot cannot put a withdrawn pair back on the map.
        self.assertEqual(self.store.lineup(FURY_128_AMATEUR)[0]['red'], 'C Reed')

    def test_same_number_and_venue_match_but_separate_cards_remain_separate(self):
        known = {FURY_128: ('mma', self.card)}
        other = dict(self.card, name='Fury FC 128 - Houston', slug='fresh-ticket-id')
        self.assertEqual(matching_show(other, known), FURY_128)
        for change in (dict(date='2027-01-31'), dict(state='ok'), dict(venue='Another arena'),
                       dict(category='boxing'), dict(name='Fury FC 129'), dict(name='Fury Amateur Series 63')):
            self.assertIsNone(matching_show(dict(other, **change), known))
        save_scan(self.store, 'registry', {FURY_128: self.card}, self.now)
        with patch('nationwide.verified_tkotix_cards', return_value=[other]):
            scan(self.store, today=self.today, only_source='TKOTIX MMA')
        self.assertEqual(set(self.store.cards()), {FURY_128})

    def test_sibling_registry_id_without_bouts_cannot_overwrite_chosen_few(self):
        card = dict(self.card, name='Chosen Few FC 30', date='2027-02-06', state='wi',
                    venue='Legacy 20 Arena, DeForest, WI', url=CHOSEN_FEW_URL)
        empty = dict(card, url=CHOSEN_FEW_URL.replace(CHOSEN_FEW[9:], EMPTY_CHOSEN_FEW[9:]))
        for batch in ([empty, card], [card, empty], [empty]):
            self.registry_scan(batch)
            self.assertEqual(set(self.store.cards()), {CHOSEN_FEW})
            self.assertEqual(self.store.card(CHOSEN_FEW)[1]['url'], CHOSEN_FEW_URL)

    def test_shared_amateur_poll_and_previous_votes_survive_merger(self):
        client = self.client()
        old = matchup_for('C Reed', 'D Blue')
        for slug, card, pair in [(FURY_128_AMATEUR, self.amateur, ('C Reed', 'D Blue')),
                                 (FURY_128, self.card, ('A Reed', 'B Blue'))]:
            save_scan(self.store, 'fixture', {slug: card}, self.now)
            with self.store.transaction(write=True) as db:
                db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)', (slug, evidence_key(card),
                   json.dumps([dict(red=pair[0], blue=pair[1], number=1, details='MMA')]), self.now))
        polls = client.application.extensions['regional_polls']
        polls.vote(FURY_128_AMATEUR, old, 'voter-one', old.red_id)
        polls.vote(FURY_128, old, 'voter-two', old.blue_id)
        polls.vote(FURY_128, old, 'voter-one', old.blue_id)
        self.assertEqual(polls.tallies(FURY_128, 'voter-one')[old.key],
                         {'counts': {old.blue_id: 2}, 'pick': old.blue_id})
        path = '/regional/events/' + FURY_128_AMATEUR + '/picks/' + old.key
        response = client.get(path, follow_redirects=True)
        self.assertEqual(response.history[0].status_code, 301)
        self.assertEqual(response.request.path, path.replace(FURY_128_AMATEUR, FURY_128))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'2 picks', response.data)

    def test_verified_promoter_fallback_and_stale_venue(self):
        client = self.client()
        for slug, old in PROMOTER_PAGES.items():
            response = client.get('/regional/events/' + old, follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.request.path.endswith(slug))
        old = dict(self.card, name='Fierce Fighting Championship 56', state='ut', date='2027-02-06',
                   venue='Utah State Fairpark, Salt Lake City, UT',
                   url='https://combatreg.com/events/FFC:' + FIERCE_56[9:])
        save_scan(self.store, 'fixture', {FIERCE_56: old}, self.now)
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)', (FIERCE_56, evidence_key(old),
               json.dumps([dict(red='A Reed', blue='B Blue', number=1, details='MMA')]), self.now))
        self.registry_scan([old])
        self.assertEqual(self.store.lineup(FIERCE_56)[0]['red'], 'A Reed')
        self.assertIn(b'Black Rock Mountain Resort', client.get('/regional/events/' + FIERCE_56).data)

    def test_primary_and_alternate_ticket_links_survive_and_are_never_duplicated(self):
        primary = 'mma-559-fights-130-mun6f9ok'
        legacy = next(x for x in ALIASES_BY_EVENT[primary] if x.startswith('ca-event'))
        self.assertEqual(REGIONAL_EVENT_ALIASES[legacy], primary)
        first, second = 'https://tickets.example/show', 'https://tickets.example/boxoffice'
        card = dict(self.card, state='ca', ticket_url=first)
        save_scan(self.store, 'fixture', {primary: card, legacy: dict(card, ticket_url=second)}, self.now)
        response = self.client().get('/regional/events/' + legacy, follow_redirects=True)
        urls = [a['href'] for a in BeautifulSoup(response.data, 'html.parser').select('a[data-regional-action=ticket_click]')]
        self.assertCountEqual(urls, [first, second, TICKETS[primary]])

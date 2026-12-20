from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from amateur_events import PACIFIC
from finish_evidence import enrich_sheets
from nationwide import NationwideStore, process_one, save_scan


SLUG = 'mma-coast-12'
URL = 'https://camomma.org/events/coast-12'
DAY = '2027-01-09'
RED = 'da1bdaee-a5ff-4b59-93d0-4d804f1d95c3'
BLUE = '3a186e45-9378-4081-ac5e-5fe3bb34eadb'
CARD = dict(state='ca', category='mma', name='Coast 12', date=DAY,
            venue='Oakland, CA', source='CAMO bout card', url=URL)
SHEET = dict(slug=SLUG, date=DAY, state='ca', event='Coast 12', source='CAMO', url=URL,
             complete=True, bouts=[dict(winner='Alex Blue', loser='Dee Red', method='TKO', round=1, time='1:20')])
HTML = f'''<link rel="canonical" href="{URL}">
<header><h1>Coast 12</h1><span data-slot="badge">amateur</span></header>
<div><p>When</p><p>Saturday, January 9, 2027</p><p>Starts 6:00 PM</p></div>
<h2>Bout Card</h2>
<div data-slot="card">
<a href="/fighters/{RED}"><p title="Red Corner">Dee Red</p>
<p class="text-muted-foreground">Berkeley, CA · 4–2–1</p></a>
<p>Bout 1</p><p>155 lbs · 3 × 2:00</p>
<a href="/fighters/{BLUE}"><p title="Blue Corner">Alex Blue</p>
<p class="text-muted-foreground">Oakland, CA · 0–0–0</p></a>
</div>'''


class EvidenceTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.store = NationwideStore(Path(root) / 'worker.db', sqlite=True)
        self.store.initialize()
        self.now = int(datetime(2027, 1, 8, 12, tzinfo=PACIFIC).timestamp())
        save_scan(self.store, 'camo', {SLUG: CARD}, self.now)
        self.enterContext(patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '0'}))
        self.fetch = self.enterContext(patch('amateur_events.fetch_html', return_value=HTML))

    def enriched(self, sheet=SHEET):
        original = deepcopy(sheet)
        with self.store.transaction() as db:
            result, = enrich_sheets(db, [sheet])
        self.assertEqual(original, sheet)
        return result['bouts'][0]

    def test_public_snapshot_follows_names_not_corner_order_and_keeps_lineup_unchanged(self):
        process_one(self.store, now=self.now)
        self.fetch.assert_called_once_with(URL)
        before = self.store.research('finish-pre:' + SLUG)
        self.assertNotIn('Berkeley', json.dumps(before))
        self.assertNotIn('hometown', json.dumps(before))
        self.assertEqual(self.store.lineup(SLUG), [dict(number=1, red='Dee Red', blue='Alex Blue',
                                                         details='155 lbs · 3 × 2:00')])
        self.fetch.return_value = HTML.replace('4–2–1', '4–3–1').replace('0–0–0', '1–0–0')
        process_one(self.store, now=self.now + 12 * 3600)  # midnight Pacific
        self.assertEqual(before, self.store.research('finish-pre:' + SLUG))
        bout = self.enriched()
        self.assertEqual((bout['winner_id'], bout['loser_id']), ('camo:' + BLUE, 'camo:' + RED))
        self.assertEqual((bout['winner_record'], bout['loser_record']), ('0-0-0', '4-2-1'))
        self.assertEqual((bout['weight_class'], bout['level']), ('155 lbs', 'amateur'))
        self.assertEqual((bout['winner_record_url'], bout['loser_record_url']), (URL, URL))
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT first_seen FROM nationwide_lineups').fetchone()[0], self.now)

    def test_no_record_guessing_and_no_completed_or_mismatched_page(self):
        for old, new in [('amateur', 'completed'), ('amateur', 'pro_am'), ('January 9', 'January 10'),
                         ('Coast 12', 'Coast 13'), (URL, URL + '-other'), ('Bout 1', 'Bout 1</p><p>Winner')]:
            with self.subTest(replacement=new):
                self.fetch.return_value = HTML.replace(old, new)
                with self.store.transaction(write=True) as db:
                    db('UPDATE nationwide_cards SET next_check=0')
                process_one(self.store, now=self.now)
                self.assertIsNone(self.store.research('finish-pre:' + SLUG))
        self.fetch.return_value = HTML.replace('0–0–0', '3–2')
        process_one(self.store, now=self.now + 5 * 3600)
        bout = self.enriched()
        self.assertNotIn('winner_record', bout)
        self.assertEqual(bout['loser_record'], '4-2-1')

    def test_refresh_crossing_midnight_cannot_capture_fight_day_records(self):
        midnight = self.now + 12 * 3600
        with patch('nationwide.time', side_effect=[midnight - 1, midnight]):
            process_one(self.store)
        self.assertIsNone(self.store.research('finish-pre:' + SLUG))
        self.assertEqual(len(self.store.lineup(SLUG)), 1)

    def test_changed_records_stay_out_of_lineup_and_withdrawal_clears_evidence(self):
        process_one(self.store, now=self.now)
        lineup = self.store.lineup(SLUG)
        self.fetch.return_value = HTML.replace('4–2–1', '4–3–1')
        process_one(self.store, now=self.now + 4 * 3600)
        self.assertEqual(self.enriched()['loser_record'], '4-3-1')
        self.assertEqual(self.store.lineup(SLUG), lineup)
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT first_seen FROM nationwide_lineups').fetchone()[0], self.now)
        self.fetch.return_value = HTML.split('<h2>')[0]
        process_one(self.store, now=self.now + 8 * 3600)
        self.assertEqual(self.enriched(), SHEET['bouts'][0])

    def test_reject_wrong_card_opponent_profile_or_stale_evidence(self):
        process_one(self.store, now=self.now)
        for change in (dict(state='nv'), dict(slug='other'), dict(date='2027-01-10'), dict(url=URL + '-other')):
            self.assertNotIn('winner_record', self.enriched(dict(SHEET, **change)))
        for change in (dict(loser='Dee Other'), dict(sport='boxing'), dict(level='pro'),
                       dict(winner_id='camo:' + RED)):
            edited = dict(SHEET['bouts'][0], **change)
            self.assertNotIn('winner_record', self.enriched(dict(SHEET, bouts=[edited])))
        with self.store.transaction(write=True) as db:
            db('UPDATE nationwide_research SET checked=?', (self.now + 12 * 3600,))
        self.assertNotIn('winner_record', self.enriched())
        with self.store.transaction(write=True) as db:
            db('UPDATE nationwide_research SET checked=?', (self.now,))
            db("UPDATE nationwide_cards SET fingerprint='new'")
        self.assertEqual(self.enriched(), SHEET['bouts'][0])

    def test_use_only_dated_pre_fight_lineup_fields(self):
        pair = dict(red='Dee Red', blue='Alex Blue', details='3 scheduled rounds · Featherweight',
                    red_fighter=dict(record='5-2-1'))
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_lineups SELECT slug, fingerprint, ?, ? FROM nationwide_cards',
               (json.dumps([pair]), self.now))
        bout = self.enriched()
        self.assertEqual(bout['weight_class'], 'Featherweight')
        self.assertNotIn('loser_record', bout)
        self.assertNotIn('level', bout)
        with self.store.transaction(write=True) as db:
            db('UPDATE nationwide_lineups SET first_seen=?', (self.now + 12 * 3600,))
        self.assertEqual(self.enriched(), SHEET['bouts'][0])

    def test_curated_mixed_card_uses_exact_discipline_never_a_different_opponent(self):
        sheet = dict(slug='tx-elevate-fight-night-23', date='2026-12-11', state='tx',
                     bouts=[dict(winner='Adel Martinez', loser='Jordan Hattarr')])
        self.assertEqual(self.enriched(sheet), dict(sheet['bouts'][0], level='amateur', weight_class='Bantamweight'))
        for fight in [dict(winner='Pierre Bakouetila', loser='Marlon Morales'),
                      dict(winner='Jordan Hattarr', loser='Adel Martinez', sport='boxing'),
                      dict(winner='Adel Martinez', loser='Jordan Other')]:
            self.assertEqual(self.enriched(dict(sheet, bouts=[fight])), fight)

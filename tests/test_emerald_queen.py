from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from amateur_coverage import event_bout_lineup
from amateur_events import PACIFIC
from nationwide import DAY, curated_cards, process_one, public_lineup, save_scan
from nationwide_store import NationwideStore
from northwest_cards import CARDS, EMERALD_QUEEN, WFC_202


VENUE = """
<div class="rich-text">
<h1>The Main Event: Powered by WFC<br>Live Professional Boxing</h1>
<h1>Saturday, January 9, 2027<br>Doors: 6PM/Fight Card: 7PM</h1>
<h4>LIVE WEIGH-INS</h4><p>Doors: 4PM</p>
<h3><u>FIGHT CARD</u><br></h3>
<p><strong>MAIN EVENT - 200 lbs, 6 rds</strong><br>Marquice "Tree" Weston (Tacoma, WA)<br>vs. Keith Berry (Las Vegas, NV)</p>
<p><strong>CO-MAIN - 138 lbs, 6 rds</strong><br>Josue Cadena (Tacoma, WA)<br>vs. Sandro Singson (Langley, BC)</p>
<p><strong>BARE KNUCKLE - 165 lbs, 5 rds</strong><br>Nathan Stolen (Hoquiam, WA)<br>vs. Jesus Velazquez (Ellensburg, WA)</p>
<p><strong>HEAVYWEIGHT - 4 rds</strong><br>Ryan Bailey (Renton, WA) - @ryanbaileyboxing<br>vs. Nick Mills (Seattle, WA)</p>
<p><strong>170 lbs - 4 rds</strong><br>Adrian Herrmann (Renton, WA) vs. Alonzo “Rocky” Sanchez (Portland, OR)</p>
<p><strong>154 lbs - 4 rds</strong><br>Malik Woolery (Seattle, WA) vs. Tyrell Pless (ATT Portland, OR)</p>
<p><strong>126 lbs - 4 rds</strong><br>Joel Hernandez (Seattle, WA) vs. Jacob Pulido (Wenatchee, WA)</p>
<p><strong>115 lbs - 4 rds</strong><br>Erik Quiroz (Seattle, WA) vs. Jaydeen Pulido (Wenatchee, WA)</p>
<p><strong>140 lbs - 4 rds</strong><br>Reth Duir (Tacoma, WA) vs. Jose Johnson (Tacoma, WA)</p>
<hr><p>Fight card subject to change.</p>
</div>"""


class EmeraldQueenTests(TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 1, 16, tzinfo=PACIFIC)
        self.card = next(c for c in curated_cards(self.now.date()) if c['slug'] == WFC_202)

    def test_reader_and_fallback_agree_on_all_nine_matchups(self):
        self.assertIn(EMERALD_QUEEN, self.card['lineup_sources'])
        with patch('nationwide.fetch_source', return_value=(EMERALD_QUEEN[1], VENUE)) as fetch:
            bouts = public_lineup(WFC_202, self.card)
        fetch.assert_called_once_with(EMERALD_QUEEN[1], ('www.emeraldqueen.com',))
        self.assertEqual(len(bouts), 9)
        self.assertEqual(bouts[2], ('Nathan Stolen', 'Jesus Velazquez', 'Bare-knuckle boxing · 5 rounds · 165 lb'))
        self.assertEqual(bouts[3], ('Ryan Bailey', 'Nick Mills', 'Heavyweight boxing · 4 rounds'))
        self.assertEqual(bouts[4][:2], ('Adrian Herrmann', 'Alonzo Sanchez'))
        fallback = event_bout_lineup(CARDS[WFC_202], None)
        self.assertEqual(bouts, [(b['red'], b['blue'], b['details']) for b in fallback])

    def test_rejects_wrong_event_conflicts_and_damaged_rows(self):
        for before, after in (('January 9', 'February 9'), ('Powered by WFC', 'Cancelled'),
                              ('Keith Berry', 'Nick Mills'), ('Keith Berry', 'TBA'),
                              ('154 lbs', 'Unknown limit'), ('FIGHT CARD', 'PAST RESULTS')):
            with self.subTest(change=after), patch('nationwide.fetch_source', return_value=(
                    EMERALD_QUEEN[1], VENUE.replace(before, after))):
                with self.assertRaises(ValueError):
                    public_lineup(WFC_202, self.card)
        with patch('nationwide.fetch_source', return_value=(EMERALD_QUEEN[1], VENUE)):
            for bad in (dict(name='WFC 203'), dict(venue='Other Venue')):
                with self.assertRaises(ValueError):
                    public_lineup(WFC_202, dict(self.card, **bad))

    def test_retry_preserves_last_good_card_then_replaces_a_changed_pair_once(self):
        root = self.enterContext(TemporaryDirectory())
        store = NationwideStore(Path(root) / 'regional.db', sqlite=True)
        store.initialize()
        now = int(self.now.timestamp())
        save_scan(store, 'existing-cards', {WFC_202: self.card}, now)
        changed = VENUE.replace('Adrian Herrmann', 'Another Boxer')
        responses = [VENUE, VENUE.replace('115 lbs', 'unknown'), changed, changed]
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='0', OPENAI_API_KEY=''), \
                patch('nationwide.fetch_source', side_effect=[(EMERALD_QUEEN[1], h) for h in responses]):
            for day, expected in enumerate(['Adrian Herrmann', 'Adrian Herrmann', 'Another Boxer', 'Another Boxer']):
                self.assertTrue(process_one(store, now=now + day * DAY))
                rows = store.lineup(WFC_202)
                self.assertEqual(len(rows), 9)
                self.assertEqual(rows[4]['red'], expected)
            self.assertFalse(store.articles(WFC_202))

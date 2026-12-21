from datetime import date
from unittest import TestCase

from finish_promoter import INDEX, discover, read_sheet
from monday_finish import eligible_sheet


URL = 'https://www.lfa.com/breno-submits-torres-in-lfa-247/'
DAY = '2026-11-20'
LEAD = 'PHOENIX, Arizona (November 20, 2026) — Legacy Fighting Alliance (LFA) returned for LFA 247.'
INDEX_ROW = f'''<article><span class="post_date">November 21, 2026</span>
<h2 class="entry-title"><a href="{URL}">Breno submits Torres in LFA 247</a></h2>
<div class="entry-content">{LEAD}</div></article>'''
SHEET = f'''<meta charset="utf-8"><link rel="canonical" href="{URL}">
<article><h1 class="entry-title">Breno submits Torres in LFA 247</h1>
<div class="entry-content"><p>FOR IMMEDIATE RELEASE</p><p>{LEAD} The three-bout card.</p>
<p>LFA 247: BRENO vs. TORRES – OFFICIAL RESULTS</p><p>MAIN CARD</p>
<ul><li><strong>Bantamweight Bout (135 lb):</strong> Marcos Breno defeats Eduardo Torres via Submission (Rear-Naked Choke), R3 0:22</li>
<li>Flyweight Bout: Chance Ikei defeats Agapito Orozco via Split Decision (30-27, 28-29, 29-28)</li></ul>
<p>PRELIMINARY CARD</p><ul>
<li>Light Heavyweight: Isaiah Parks defeats Delsin Gray by TKO (ground and pound) at 2:13 of Round 1</li>
</ul></div></article>'''


class PromoterResultsTests(TestCase):
    def test_discovery_uses_local_dateline_not_post_date_and_only_us_recaps(self):
        day = date.fromisoformat(DAY)
        self.assertEqual(list(discover(day, day, {INDEX: INDEX_ROW.encode() * 2}.__getitem__)), [(DAY, URL)])
        for index in (INDEX_ROW.replace('Arizona', 'Brazil'),
                      INDEX_ROW.replace('November 20', 'November 19'),
                      INDEX_ROW.replace(LEAD, 'FRIDAY, NOVEMBER 20, 2026: WEIGH-IN RESULTS'),
                      INDEX_ROW.replace('www.lfa.com', 'www.lfa.com.example.org')):
            self.assertEqual(list(discover(day, day, {INDEX: index.encode()}.__getitem__)), [])
        self.assertEqual(list(discover(date(2026, 11, 21), date(2026, 11, 22),
                                       lambda _: INDEX_ROW.encode())), [])

    def test_complete_sheet_includes_prelims_and_handles_three_clock_formats(self):
        sheet = read_sheet(DAY, URL, SHEET.encode())
        self.assertTrue(eligible_sheet(sheet, date(2026, 11, 22)))
        self.assertEqual(sheet['promoter'], 'Legacy Fighting Alliance')
        self.assertEqual((sheet['city'], sheet['state'], sheet['event']), ('Phoenix', 'az', 'LFA 247'))
        self.assertEqual(sheet['bouts'], [
            dict(winner='Marcos Breno', loser='Eduardo Torres', method='Submission (Rear-Naked Choke)',
                 round=3, time='0:22', sport='mma', weight_class='Bantamweight'),
            dict(winner='Chance Ikei', loser='Agapito Orozco', method='split decision',
                 round=None, time='', sport='mma', weight_class='Flyweight', scores=[[30, 27], [28, 29], [29, 28]]),
            dict(winner='Isaiah Parks', loser='Delsin Gray', method='TKO (ground and pound)',
                 round=1, time='2:13', sport='mma', weight_class='Light Heavyweight')])
        earlier = SHEET.replace('LFA 247: BRENO vs. TORRES – OFFICIAL RESULTS', 'Official LFA 247 Results')
        earlier = earlier.replace('defeats Delsin Gray by TKO (ground and pound) at 2:13 of Round 1',
                                  'def. Delsin Gray via TKO – Round 1, 2:13')
        self.assertEqual(read_sheet(DAY, URL, earlier.encode())['bouts'][-1]['time'], '2:13')

    def test_scores_must_match_the_verdict_and_level_must_be_explicit(self):
        amended = SHEET.replace('Flyweight Bout', 'Amateur Flyweight Bout').replace('28-29', '29-28')
        bouts = read_sheet(DAY, URL, amended.encode())['bouts']
        self.assertEqual(bouts[1]['level'], 'amateur')
        self.assertNotIn('scores', bouts[1])
        self.assertNotIn('level', bouts[0])
        mixed = amended.replace('Amateur Flyweight', 'Pro-Am Flyweight')
        self.assertNotIn('level', read_sheet(DAY, URL, mixed.encode())['bouts'][1])

    def test_wrong_source_event_and_incomplete_sheets_are_rejected(self):
        self.assertIsNone(read_sheet('2026-11-21', URL, SHEET.encode()))
        self.assertIsNone(read_sheet(DAY, URL + '?other', SHEET.encode()))
        for before, after in ((URL, URL + 'other'), ('Arizona', 'Brazil'), ('Arizona', 'TBD'),
                              ('LFA 247:', 'LFA 248:'), ('OFFICIAL RESULTS', 'WEIGH-IN RESULTS'),
                              ('PRELIMINARY CARD', 'Upcoming bouts'), ('three-bout', 'four-bout'),
                              ('Isaiah Parks', 'Chance Ikei'), ('Isaiah Parks', 'To be determined'),
                              ('Light Heavyweight', 'Light Heavyweight Kickboxing'),
                              ('Split Decision', 'Result pending'), ('0:22', '1:61'),
                              ('0:22', '0:00'), ('R3', 'R6'), ('</ul>', '<li>TBD</li></ul>')):
            with self.subTest(after=after):
                self.assertIsNone(read_sheet(DAY, URL, SHEET.replace(before, after).encode()))

    def test_named_pending_pair_counts_without_adding_a_winner(self):
        row = '<li>Flyweight Bout: Pat Storm vs. Alex Rossi — Result pending</li>'
        release = SHEET.replace('three-bout', 'four-bout').replace('</ul>', row + '</ul>', 1)
        sheet = read_sheet(DAY, URL, release.encode())
        self.assertFalse(sheet['complete'])
        self.assertEqual((sheet['listed_count'], len(sheet['bouts'])), (4, 3))
        self.assertNotIn('Pat Storm', str(sheet))
        for old, new in (('four-bout', 'five-bout'), ('Pat Storm', 'Isaiah Parks'), ('Alex Rossi', 'TBD'),
                         ('Result pending', 'under review'), ('Alex Rossi', 'Alex Rossi no contest'),
                         ('Flyweight Bout: Pat', 'Kickboxing Flyweight Bout: Pat')):
            with self.subTest(change=new):
                self.assertIsNone(read_sheet(DAY, URL, release.replace(old, new).encode()))

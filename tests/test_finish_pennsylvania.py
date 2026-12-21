from datetime import date
from unittest import TestCase
from unittest.mock import Mock, patch

from finish_pennsylvania import DIRECTORY, INDEX, discover, read_sheet


DAY = '2026-12-12'
URL = 'https://www.pa.gov' + DIRECTORY + '2026/2026-12-12%20mma%20results.pdf'
META = dict(venue='Valley Forge Casino', city='King of Prussia', sport='mma')
LABEL = 'December 12, 2026 - MMA - Valley Forge Casino - King of Prussia, PA'
HEADER = """PENNSYLVANIA DEPARTMENT OF STATE
STATE ATHLETIC COMMISSION
Location:   Valley Forge Casino                2525 North 7th Street
Date:       12/12/2026                        Harrisburg, Pennsylvania
Event:      MIXED MARTIAL
            ARTS
Rounds   Contestants                           Result         State     Weight     Birth Date   Fed Id            Remarks
"""
MMA = """       3 MILLER, JOSIAH                    L SPL 3RD        NJ
         CALDWELL-SYKES,                   W SPL 3RD        NJ
         CHRISTIAN
       3 HARTEY, COLIN                     L TAP 1RD        PA
         DOLDY, STEVEN                     W TAP 1RD        NJ                                                  :48 Rd-1 Guillotine"""
BOX = """       4 RUIZ, MICHAEL                     DRAW DRW         NJ
                                           4RD
         CRAIG, DARRYL                     DRAW DRW         NJ
                                           4RD
       8 THOMPSON, DENNIS                  W TKO 1RD        PA                                                  TKO Win @ :54 Round
                                                                                                                1
         GUEVARA, ALBERTO                  L TKO 1RD        CA                                                  60 Day suspension"""


class PennsylvaniaResultsTests(TestCase):
    def test_only_supported_in_state_commission_links_in_window(self):
        anchor = f'<a href="{URL}">{LABEL}</a>'
        html = ''.join([anchor, anchor, anchor.replace(URL, 'https://example.org/test.pdf'),
                        anchor.replace('www.pa.gov', 'www.pa.gov.example.org'),
                        anchor.replace('mma', 'kb').replace('MMA', 'Kickboxing'),
                        anchor.replace('mma', 'de').replace(', PA', ', DE'),
                        anchor.replace('mma', 'early').replace('December 12', 'December 11')])
        get = Mock(return_value=html.encode())
        day = date.fromisoformat(DAY)
        self.assertEqual(list(discover(day, day, get)), [(DAY, URL, META)])
        get.assert_called_once_with(INDEX)
        conflict = anchor + anchor.replace('King of Prussia', 'Pittsburgh')
        self.assertEqual(list(discover(day, day, lambda url: conflict.encode())), [])

    def sheet(self, *pages, meta=META):
        with patch('finish_pennsylvania.PdfReader') as reader:
            reader.return_value.is_encrypted = False
            reader.return_value.pages = [Mock(**{'extract_text.return_value': text}) for text in pages]
            return read_sheet(DAY, URL, b'%PDF-test', meta)

    def test_wrapped_names_time_and_hold(self):
        sheet = self.sheet('Promoter:   BICKINGS, MIKE       Commission staff\n' + HEADER + MMA)
        self.assertTrue(sheet['complete'])
        self.assertEqual(sheet['promoter'], 'Mike Bickings')
        self.assertEqual(sheet['city'], 'King of Prussia')
        first, second = sheet['bouts']
        self.assertEqual(first['winner'], 'Christian Caldwell-Sykes')
        self.assertEqual(first['method'], 'Split decision')
        self.assertEqual(second, dict(winner='Steven Doldy', loser='Colin Hartey', round=1,
                                     time='0:48', method='Submission (guillotine choke)', sport='mma'))
        self.assertEqual(self.sheet(HEADER + MMA.replace(':48', '7 Sec'))['bouts'][1]['time'], '0:07')

    def test_boxing_draw_and_stoppage(self):
        page = HEADER.replace('MIXED MARTIAL\n            ARTS', 'BOXING') + BOX
        sheet = self.sheet(page, meta=dict(META, sport='boxing'))
        self.assertNotIn('promoter', sheet)
        first, second = sheet['bouts']
        self.assertEqual((first['method'], first['round']), ('Draw', 4))
        self.assertEqual((second['winner'], second['time'], second['sport']), ('Dennis Thompson', '0:54', 'boxing'))

    def test_mma_pending_requires_both_sides_and_no_contradictory_evidence(self):
        rows = MMA + """
       3 MILLER, DAVID                     W UNA 3RD        NJ
         SEARS, MASON                      L UNA 3RD        NJ
       3 HALL, SETH                        PENDING          NJ
         LIMA, JOHN                        PENDING          NJ"""
        sheet = self.sheet(HEADER + rows)
        self.assertFalse(sheet['complete'])
        self.assertEqual((sheet['listed_count'], len(sheet['bouts'])), (4, 3))
        self.assertNotIn('Seth Hall', str(sheet))
        for old, new in [('PENDING', 'W TKO 2RD'), ('PENDING', 'L PENDING'),
                         ('3 HALL', 'HALL'), ('LIMA, JOHN', 'DOLDY, STEVEN')]:
            self.assertIsNone(self.sheet(HEADER + rows.replace(old, new, 1)))

    def test_reject_any_unverified_page_or_inconsistent_pair(self):
        page = HEADER + MMA
        for before, after in [('12/12', '12/11'), ('Valley Forge', 'Other'), ('MIXED MARTIAL', 'KICKBOXING'),
                              ('W TAP', 'L TAP'), ('L TAP', 'L TKO'), (':48', '1:92'), ('Rd-1', 'Rd-2'),
                              ('3 MILLER', 'MILLER'), ('W SPL', 'W UNK')]:
            with self.subTest(before=before):
                self.assertIsNone(self.sheet(page.replace(before, after)))
        self.assertIsNone(self.sheet(page, page))
        self.assertIsNone(self.sheet(page, HEADER + BOX))
        self.assertIsNone(self.sheet(page, meta=dict(META, sport='boxing')))
        self.assertIsNone(self.sheet(page, meta=None))
        self.assertIsNone(self.sheet(page, ''))
        self.assertIsNone(self.sheet(page.rsplit('\n', 1)[0]))
        with self.assertLogs('pypdf', level='WARNING'):
            self.assertIsNone(read_sheet(DAY, URL, b'%PDF-broken', META))

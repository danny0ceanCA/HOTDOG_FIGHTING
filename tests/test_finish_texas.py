from datetime import date
from unittest import TestCase
from unittest.mock import Mock, patch

from finish_texas import INDEX, discover, read_sheet


DAY = '2026-12-11'
URL = 'https://www.tdlr.texas.gov/sports/results/2026-12-11-20270068-lopez-houston.pdf'
HEADER = '''Texas Dept. of Licensing and Regulation
Date: 12/11/26 EVENT # 20270068
City: HOUSTON, TX. PROMOTER LOPEZ SPORTS & ENTR.'''
COLUMNS = """                Contestant's Name /        Texas
Bout #          Residence (city/state)    MMA ID   License   Rounds   Results/Remarks   Until
"""
MIXED = '''                SAUL OLIVARES     12/10/2031  11/19/2027  CEJA BY KO
  1             HOUSTON, TX.     TX195-383  GOOD   3X3
                JOHNY CEJA        11/21/2030  11/30/2027
MMA             SAN ANTONIO, TX.     GOOD    0:16 OF FIRST ROUND
                ERIC PACHECO      12/10/2031  11/8/2027    PACHECO BY DECISION
  2             HOUSTON, TX.     TX195-380  GOOD   3X2   THOMPSON  29  25
                ANGEL RAZO        12/10/2031  12/14/2027  MOSS  29  25
MUY THAI        ALVIN, TX     GOOD   DELGADO  29  25'''
BOXING = '''                RAIKO SANTANA    12/8/2026  APP IN  SANTANA BY KO
  1             EL PASO, TX    FL824920  FOLDER  169.86  2:39 ROUND 3
LOS SANTOS      JESUS MALDONADO    6/27/2030  1/16/2027
                LAREDO, TX   TX1098433  45279  168.2'''


def read(*pages, header=HEADER, metadata=None, boxing=False):
    columns = COLUMNS.replace('MMA ID', 'Boxers') if boxing else COLUMNS
    with patch('finish_texas.PdfReader') as reader:
        reader.return_value.is_encrypted = False
        reader.return_value.pages = [Mock(extract_text=Mock(side_effect=[header, columns + page])) for page in pages]
        return read_sheet(DAY, URL, b'%PDF-1.7', metadata)


class TexasResultsTests(TestCase):
    def test_csv_ignores_pending_canceled_offsite_and_outside_window(self):
        row = f'12/11/2026, Lopez Sports & Entertainment, Amateur Kickboxing, Houston, {URL},'
        get = Mock(return_value=('DATE,PROMOTER,CATEGORY,LOCATION,RESULTS,NOTES\n' + '\n'.join([
            row, row, row.replace(URL, ''), row.replace('www.tdlr.texas.gov', 'other.example'),
            row.replace('lopez', 'other') + ' Canceled', row.replace('12/11', '12/10').replace('12-11', '12-10'),
        ])).encode())
        day = date.fromisoformat(DAY)
        (listed, url, metadata), = discover(day, day, get)
        get.assert_called_once_with(INDEX)
        self.assertEqual((listed, url), (DAY, URL))
        first, rest = MIXED.split('\n', 1)
        sheet = read(first, rest, metadata=metadata)
        self.assertTrue(sheet['complete'])
        self.assertEqual(sheet['city'], 'Houston')
        self.assertEqual(sheet['promoter'], 'Lopez Sports & Entertainment')
        self.assertEqual(sheet['bouts'], [dict(winner='Johny Ceja', loser='Saul Olivares', method='KO',
                                               time='0:16', round=1, sport='mma')])

    def test_boxing_excludes_referee_from_name(self):
        self.assertEqual(read(BOXING, boxing=True)['bouts'], [
            dict(winner='Raiko Santana', loser='Jesus Maldonado', method='KO', time='2:39', round=3, sport='boxing')])

    def test_no_partial_sheet_or_guessed_winner(self):
        for bad in (MIXED.replace('SAUL OLIVARES', 'SAUL CEJA'), MIXED.replace('0:16', '3:01'),
                    MIXED.replace('MUY THAI', 'UNKNOWN'), MIXED.replace('CEJA BY KO', 'TBD'),
                    MIXED.rsplit('\n', 1)[0], MIXED.replace('  2 ', '  3 ')):
            self.assertIsNone(read(bad))
        self.assertIsNone(read(MIXED, header=HEADER.replace('12/11', '12/10')))
        self.assertIsNone(read(MIXED, header=HEADER.replace('20270068', '20270067')))
        self.assertIsNone(read_sheet(DAY, URL, b'No report yet'))

    def test_validates_two_surnames_against_scorecards(self):
        layout = '''MMA             BRIAN JACKSON    12/11/2031  12/8/2027  CHURCH BY DECISION
  1             AMARILLO, TX    3X3   JUDGE  27 - 30
                LOGAN CHURCH    5/23/2031  12/1/2027  JUDGE  28 - 29
MENARD          TUCSON, AZ   JUDGE  29 - 28'''
        meta = dict(LOCATION='Houston', PROMOTER='Lopez Sports', CATEGORY='Amateur MMA')
        self.assertEqual(read(layout, metadata=meta)['bouts'], [
            dict(winner='Logan Church', loser='Brian Jackson', method='Split decision', time='', round=3,
                 sport='mma', level='amateur', scores=[[30, 27], [29, 28], [28, 29]])])
        self.assertNotIn('scores', read(layout.replace('29 - 28', ''))['bouts'][0])
        self.assertIsNone(read(layout.replace('CHURCH BY', 'JACKSON BY')))
        self.assertIsNone(read(layout.replace('CHURCH BY', 'JONES BY')))

    def test_cross_checks_index_and_explicit_sport(self):
        metadata = dict(LOCATION='Houston', PROMOTER='Lopez Sports', CATEGORY='Amateur Kickboxing')
        self.assertIsNone(read(MIXED, metadata=dict(metadata, LOCATION='Dallas')))
        self.assertIsNone(read(MIXED, metadata=dict(metadata, PROMOTER='Other Promoter')))
        no_labels = MIXED.replace('MMA', '   ').replace('MUY THAI', '        ')
        self.assertIsNone(read(no_labels, metadata=metadata))
        self.assertIsNone(read(no_labels))

    def test_numbered_mma_pair_marked_pending_without_a_clock(self):
        block = '\n'.join(MIXED.splitlines()[:4])
        rows = [block.replace('CEJA', name).replace('OLIVARES', name + 'S').replace('  1 ', f'  {n} ')
                for n, name in enumerate(('WOOD', 'JAME', 'RAY', 'COLE'), 1)]
        rows[-1] = rows[-1].replace('COLE BY KO', 'PENDING').replace('0:16 OF FIRST ROUND', '')
        layout = '\n'.join(rows)
        sheet = read(layout)
        self.assertFalse(sheet['complete'])
        self.assertEqual((sheet['listed_count'], len(sheet['bouts'])), (4, 3))
        self.assertNotIn('Cole', str(sheet))
        for old, new in [('PENDING', 'IN DISPUTE'), ('COLE', 'WOOD'), ('  4 ', '  5 ')]:
            self.assertIsNone(read(layout.replace(old, new)))
        self.assertIsNone(read(layout + ' 0:16 OF FIRST ROUND'))

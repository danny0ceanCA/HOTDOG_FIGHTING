from datetime import date
from unittest import TestCase
from unittest.mock import Mock, patch

from finish_louisiana import INDEX, discover, read_sheet


DAY = '2026-12-12'
URL = 'https://lsacomm.com/wp-content/uploads/2026/12/LSAC-20261212-Baton-Rouge-BotB-Results.pdf'
BOX = dict(event='Boxing on the Bluffs - TCC', city='Baton Rouge', sport='boxing')
PAGE = """Louisiana State  Commission Members
Athletic Commission  William Gray
Date:  12/12/2026
Location:  Southern Univ - Baton Rouge
Contestants  Results  Federal I D  D.O.B.  Rds  Wt.  RemarksScoring
Ratavious Thrasher  Kevin Allen  60 Day Suspension
Mount Vernon, NY  Winner
VS  Noah Cutter  Sparky McDuffie  3
Noah Cutter  By KO  Tracy Deruise
Defuniak Springs, FL  1:20 in the 1st  Jason Bourg
Eric Walker  Bruce McDaniel
Plaquemine, LA  Winner
VS  Eric Walker  Sparky McDuffie  80  72  8
Rance Ward  Unanimous Decision  Tracy Deruise
Houma, LA  Jason Bourg  80  72"""
MMA = dict(event='Fury FC 122', city='Westwego', sport='mma')
FORM = {'EventName': 'Fury Fighting Championship 122', 'DateYear': '2026', 'DateMonth': '07',
        'DateDay': '24', 'EventCity': 'Westwego', 'EventState': 'Louisiana',
        'boutRow1-bout': '1', 'boutRow1-fighter1Name': 'Brett Kelly', 'boutRow1-fighter2Name': 'Orlando Davila',
        'boutRow1-winningRound': '3', 'boutRow1-rounds': '3', 'boutRow1-winningTime': 'End',
        'boutRow1-winningMethod': 'Unanimous Decision', 'boutRow1-winner_fighter': '/2',
        'boutRow1-discipline(JL)': 'MMA'}


class LouisianaResultsTests(TestCase):
    def test_filter_index_and_keep_metadata(self):
        row = f'''<tr><td>December 12, 2026</td><td>Boxing on the Bluffs -  TCC</td>
        <td>Clark Activity Center - Baton Rouge</td><td>2026</td><td>Boxing</td>
        <td><a href="{URL}">RESULTS</a></td></tr>'''
        html = '<table>' + row * 2 + row.replace('lsacomm.com', 'lsacomm.com.invalid')
        html += row.replace('Boxing</td>', 'Wrestling</td>') + row.replace('12,', '11,').replace('BotB', 'X')
        get = Mock(return_value=(html + '</table>').encode())
        day = date.fromisoformat(DAY)
        self.assertEqual(list(discover(day, day, get)), [(DAY, URL, BOX)])
        get.assert_called_once_with(INDEX)

    def sheet(self, *pages, fields=None):
        with patch('finish_louisiana.PdfReader') as reader:
            doc = reader.return_value
            doc.is_encrypted = False
            doc.pages = [Mock(rotation=0, **{'extract_text.return_value': page}) for page in pages]
            if fields:
                doc.get_fields.return_value = {k: {'/V': v} for k, v in fields.items()}
                return read_sheet('2026-07-24', URL.replace('20261212', '20260724'), b'%PDF-x', MMA)
            return read_sheet(DAY, URL, b'%PDF-x', BOX)

    def test_boxing_second_corner_finish_and_draw(self):
        sheet = self.sheet(PAGE)
        self.assertTrue(sheet['complete'])
        first, second = sheet['bouts']
        self.assertEqual(first, dict(winner='Noah Cutter', loser='Ratavious Thrasher', method='KO',
                                     round=1, time='1:20', sport='boxing'))
        self.assertEqual((second['method'], second['round'], second['time']), ('Unanimous decision', 8, ''))
        self.assertNotIn('scores', second)
        complete = PAGE.replace('Unanimous Decision  Tracy Deruise', 'Unanimous Decision  Tracy Deruise  80  72')
        self.assertEqual(self.sheet(complete)['bouts'][1]['scores'], [[80, 72], [80, 72], [80, 72]])
        reversed_card = complete.replace('VS  Eric Walker', 'VS  Rance Ward').replace('80  72', '72  80')
        self.assertEqual(self.sheet(reversed_card)['bouts'][1]['scores'], [[80, 72], [80, 72], [80, 72]])
        draw = PAGE.replace('VS  Eric Walker', 'VS  SPLIT DECISION').replace('Unanimous Decision', 'DRAW')
        self.assertEqual(self.sheet(draw)['bouts'][1]['method'], 'Split draw')

    def test_entire_sheet_required(self):
        for old, new in [('Baton Rouge', 'Gretna'), ('12/12', '12/11'), ('VS  Noah', 'VS  Another'),
                         ('1:20', '1:72'), ('1st', '4th'), ('By KO', 'TBD')]:
            with self.subTest(old=old):
                self.assertIsNone(self.sheet(PAGE.replace(old, new)))
        self.assertIsNone(self.sheet(PAGE, ''))
        self.assertIsNone(self.sheet(PAGE, PAGE))
        self.assertIsNone(self.sheet(PAGE.rsplit('\n', 1)[0]))

    def test_form_uses_checked_corner_and_individual_discipline(self):
        result = 'MIXED MARTIAL ARTS BOUT RESULTS'
        self.assertEqual(self.sheet(result, fields=FORM)['bouts'][0]['winner'], 'Orlando Davila')
        scored = FORM | {'EventPromoter': 'Eric Garcia', 'boutRow1-status': '/2'}
        for i in (1, 2, 3):
            scored[f'boutRow1-judge{i}winnersScore'] = '30'
            scored[f'boutRow1-judge{i}losersScore'] = '27'
        sheet = self.sheet(result, fields=scored)
        self.assertEqual(sheet['promoter'], 'Eric Garcia')
        self.assertEqual(sheet['bouts'][0]['level'], 'amateur')
        self.assertEqual(sheet['bouts'][0]['scores'], [[30, 27], [30, 27], [30, 27]])
        changed = scored | {'boutRow1-judge1winnersScore': '26', 'boutRow1-status': '/Off'}
        bout = self.sheet(result, fields=changed)['bouts'][0]
        self.assertNotIn('scores', bout)
        self.assertNotIn('level', bout)
        second = {'boutRow2-bout': '2', 'boutRow2-status': '/1', 'boutRow2-fighter1Name': 'First Fighter',
                  'boutRow2-fighter2Name': 'Second Fighter', 'boutRow2-winningRound': '1',
                  'boutRow2-rounds': '4', 'boutRow2-winningTime': '1:00', 'boutRow2-winningMethod': 'TKO',
                  'boutRow2-winner_fighter': '/1', 'boutRow2-discipline(JL)': 'Boxing'}
        bouts = self.sheet(result, fields=FORM | second)['bouts']
        self.assertEqual([b['sport'] for b in bouts], ['mma', 'boxing'])
        self.assertEqual(bouts[1]['level'], 'pro')
        for key, value in [('boutRow1-winner_fighter', '/Off'), ('boutRow1-discipline(JL)', 'Kickboxing'),
                           ('EventName', 'Fury FC 123'), ('DateDay', '23'), ('EventCity', 'Gretna')]:
            self.assertIsNone(self.sheet(result, fields=FORM | {key: value}))

    def test_mma_form_counts_only_named_mma_rows_with_no_outcome(self):
        fields = FORM.copy()
        for n, name in enumerate(('Gray', 'Hill', 'Cruz', 'Lane'), 2):
            fields.update({k.replace('Row1-', f'Row{n}-'): v for k, v in FORM.items() if k.startswith('boutRow')})
            fields.update({f'boutRow{n}-bout': str(n), f'boutRow{n}-fighter1Name': f'John {name}',
                           f'boutRow{n}-fighter2Name': f'Pete {name}'})
        fields['boutRow4-discipline(JL)'] = 'Boxing'
        fields.update({'boutRow5-winner_fighter': '/Off', 'boutRow5-winningRound': '',
                       'boutRow5-winningMethod': '', 'boutRow5-winningTime': ''})
        title = 'MIXED MARTIAL ARTS BOUT RESULTS'
        sheet = self.sheet(title, fields=fields)
        self.assertFalse(sheet['complete'])
        self.assertEqual(sheet['listed_count'], 4)
        self.assertEqual(sum(b['sport'] == 'mma' for b in sheet['bouts']), 3)
        self.assertNotIn('John Lane', str(sheet))
        for key, value in [('winningMethod', 'TKO'), ('judge1winnersScore', '30'), ('fighter1Name', 'John Gray'),
                           ('fighter2Name', 'To Be Determined'), ('discipline(JL)', 'Boxing')]:
            with self.subTest(field=key):
                self.assertIsNone(self.sheet(title, fields=fields | {'boutRow5-' + key: value}))

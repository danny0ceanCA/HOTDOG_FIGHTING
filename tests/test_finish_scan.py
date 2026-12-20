from datetime import date
from io import BytesIO
import subprocess
from unittest import TestCase
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

import finish_louisiana
from finish_feeds import read_feed
from finish_louisiana_scan import scan_document


DAY = '2026-12-05'
URL = 'https://lsacomm.com/wp-content/uploads/2026/12/test-results.pdf'
META = dict(event='Bayou Fighting Championship 80', city='Kenner', sport='mma')


def image_report(*, both=False):
    """Make an image-only commission layout with synthetic results, no text layer."""
    image = Image.new('L', (3564, 2754), 255)
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size=11):
        draw.text((round(x * 3), round(y * 3)), text, font=ImageFont.load_default(size=3 * size),
                  anchor='lm', fill=0)

    label(32, 42, 'MIXED MARTIAL ARTS BOUT RESULTS', 20)
    label(670, 81, 'Kenner')
    label(670, 104, 'Louisiana')
    label(670, 128, META['event'])
    label(1010, 81, '12')
    label(1038, 81, '05')
    label(1067, 81, '2026')
    label(199, 418, 'FIGHTER NAME')
    label(518, 418, 'WINNER')
    label(691, 418, 'METHOD')
    for index in range(4):
        top = 428.2 + index * 95.2
        for side, offset in enumerate((27.4, 60)):
            pos = (1632, round((top + offset) * 3))
            draw.circle(pos, radius=19, outline=125, width=4)
            if index < 3 and (side == (index % 2) or both):
                draw.circle(pos, radius=9, fill=0)
        if index == 3:
            break
        label(51, top + 44, str(index + 1), size=10)
        label(98, top + 44, '3')
        label(143, top + 86, 'MMA')
        label(198, top + 24, ('David Hill', 'Mark Young', 'Ryan Green')[index])
        label(198, top + 71, ('Max Adams', 'Brian Jones', 'James King')[index])
        label(598, top + 44, '2', size=10)
        label(630, top + 44, '2:30')
        label(670, top + 14, 'TKO')
    output = BytesIO()
    # A 4.5x rendering of the commission's 792 x 612 pt landscape page.
    image.save(output, format='PDF', resolution=324, quality=98)
    return output.getvalue()


class CommissionScanTests(TestCase):
    def test_image_pdf_enters_weekly_feed_through_public_index(self):
        index = f'''<table><tr><td>December 5, 2026</td><td>{META['event']}</td>
                    <td>Kenner, LA</td><td>2026</td><td>MMA</td><td><a href="{URL}">Results</a></td>
                    </tr></table>'''.encode()
        with patch('finish_feeds.fetch_document', side_effect=[index, image_report()]):
            result = read_feed('la', date(2026, 11, 30), date(2026, 12, 6), [])
        self.assertFalse(result['failed'])
        card, = result['sheets']
        self.assertEqual(card['authority'], 'commission')
        self.assertEqual(card['url'], URL)
        self.assertEqual([b['winner'] for b in card['bouts']], ['David Hill', 'Brian Jones', 'Ryan Green'])
        self.assertEqual(card['bouts'][1]['loser'], 'Mark Young')
        self.assertEqual(card['bouts'][0]['time'], '2:30')

    def test_ambiguous_marks_cannot_produce_results(self):
        self.assertIsNone(scan_document(image_report(both=True)))

    def test_timeout_is_retryable(self):
        with patch('finish_louisiana_scan.subprocess.run', side_effect=subprocess.TimeoutExpired('scan', 25)):
            with self.assertRaises(OSError):
                scan_document(b'%PDF-')

    def test_event_match_and_whole_card_validation(self):
        bout = dict(sport='mma', winner='David Hill', loser='Max Adams', scheduled=3,
                    round=1, time='1:30', method='KO')
        source = dict(date=DAY, city='Kenner', event='BFC 80', bouts=[bout, dict(sport='kickboxing')])

        def read(**changes):
            with patch('finish_louisiana.scan_document', return_value=dict(source, **changes)):
                return list(finish_louisiana._scanned_bouts(b'', DAY, META['event'], META['city']))

        self.assertEqual(len(read()), 1)
        for change in [dict(date='2026-12-06'), dict(city='Baton Rouge'), dict(event='BFC 81')]:
            self.assertEqual(read(**change), [])
        for change in (dict(round=4), dict(time='1:75'), dict(method='Split decision'), dict(time='0:00')):
            with self.assertRaises(ValueError):
                read(bouts=[bout, dict(bout, **change)])

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from amateur_events import cached_amateur_events, parse_camo, parse_usa_boxing, refresh_amateur_events
from app import create_app


CAMO = '''
<a href="/events/california-card">
  <div><span>Dec</span><span>11</span><span>2099</span></div>
  <div><p>California Card</p><p>Hard Rock Live · Wheatland, CA</p></div>
  <div><span data-slot="badge">pro am</span></div>
</a>
'''
BOXING = '''
<div class="card-body">
  <h6 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=101">California Boxing</a></h6>
  <p>12/12/2099 - 12/13/2099<br>(San Jose, CA)</p>
</div>
<div class="card-body">
  <h6 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=102">Nevada Boxing</a></h6>
  <p>12/12/2099<br>(Reno, NV)</p>
</div>
'''


class AmateurCalendarTests(unittest.TestCase):
    def test_parsers_keep_california_events_and_pro_am_label(self):
        mma = parse_camo(CAMO + CAMO.replace('Wheatland, CA', 'Reno, NV'))
        self.assertEqual(len(mma), 1)
        self.assertEqual(mma[0]['details'], 'Pro-am card')
        boxing = parse_usa_boxing(BOXING)
        self.assertEqual([card['name'] for card in boxing], ['California Boxing'])
        self.assertEqual(boxing[0]['end_date'], '2099-12-13')

    def test_refresh_updates_dates_and_keeps_last_good_source(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            app = create_app(db_file)
            with patch('amateur_events.fetch_html', side_effect=[CAMO, BOXING]):
                self.assertEqual(refresh_amateur_events(db_file), {'mma': 1, 'boxing': 1})
            moved = BOXING.replace('12/12/2099 - 12/13/2099', '12/18/2099')
            with patch('amateur_events.fetch_html', side_effect=[OSError(), moved]):
                self.assertEqual(refresh_amateur_events(db_file), {'mma': None, 'boxing': 1})
            self.assertEqual(cached_amateur_events(db_file)['boxing'][0]['date'], '2099-12-18')
            with patch('amateur_events.fetch_html') as fetch:
                response = app.test_client().get('/amateur')
                fetch.assert_not_called()
            self.assertIn(b'California Card', response.data)
            self.assertIn(b'California Boxing', response.data)
            self.assertNotIn(b'Nevada Boxing', response.data)

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import NV_BOXING_URL, cached_amateur_events, refresh_nevada_events
from app import create_app
from nevada_calendar import nsac_feed, parse_nsac_calendar


BOXING = '''<div class="card-body"><h3 class="card-title">
<a href="/wp15/Events2/ViewEvt-wp.php?EventID=34567">Northern Nevada Gloves</a></h3>
<p>1/21/2099 - 1/22/2099 (Reno, NV)</p></div>
<div class="card-body"><h3 class="card-title">
<a href="/wp15/Events2/ViewEvt-wp.php?EventID=76543">California Gloves</a></h3>
<p>1/21/2099 (Sacramento, CA)</p></div>'''


def commission_calendar(summary='PRO MMA Event', organizer='Regional Fight Promotions'):
    return '\r\n'.join([
        'BEGIN:VCALENDAR', 'BEGIN:VEVENT', 'UID:fight-1@example', f'SUMMARY:{summary}',
        'DTSTART:20990122T020000Z', r'LOCATION:Arena\, Reno\, NV',
        f'DESCRIPTION:{organizer} will promote a professional', '  MMA event.',
        'END:VEVENT', 'END:VCALENDAR', '',
    ])


class NevadaCalendarTests(unittest.TestCase):
    def test_commission_uses_local_dates_and_skips_weigh_ins_and_ufc(self):
        earliest = date(2099, 1, 1)
        [card] = parse_nsac_calendar(commission_calendar(), 'professional', earliest)
        self.assertEqual(card['date'], '2099-01-21')
        self.assertEqual(card['starts_at'], '2099-01-21T18:00:00-08:00')
        self.assertEqual(card['venue'], 'Arena, Reno, NV')
        self.assertEqual(card['sport_label'], 'Pro MMA')
        for ical in (commission_calendar('PRO MMA weigh-in'), commission_calendar(organizer='UFC')):
            self.assertEqual(parse_nsac_calendar(ical, 'professional', earliest), [])

    def test_independent_refresh_keeps_last_good_source_and_hides_cancellations(self):
        folder = self.enterContext(TemporaryDirectory())
        db = Path(folder) / 'news.db'
        client = create_app(db, discussion_database_url='').test_client()
        responses = {NV_BOXING_URL: BOXING, nsac_feed('professional'): commission_calendar(),
                     nsac_feed('amateur'): 'BEGIN:VCALENDAR\nEND:VCALENDAR'}
        with patch('amateur_events.fetch_html', side_effect=responses.__getitem__):
            self.assertEqual(refresh_nevada_events(db), {'nv-usab': 1, 'nv-nsac-professional': 1, 'nv-nsac-amateur': 0})
        cache = cached_amateur_events(db)
        [card] = cache['nv-nsac-professional']
        path = f'/regional/events/{card["slug"]}'
        self.assertEqual(client.get(path).status_code, 200)
        self.assertIn(path.encode(), client.get('/regional/mma?state=nv').data)
        self.assertNotIn(path.encode(), client.get('/regional/mma').data)
        responses.update({NV_BOXING_URL: 'Temporary outage',
                          nsac_feed('professional'): commission_calendar('PRO MMA Event - CANCELLED')})
        with patch('amateur_events.fetch_html', side_effect=responses.__getitem__):
            self.assertEqual(refresh_nevada_events(db), {'nv-usab': None, 'nv-nsac-professional': 0, 'nv-nsac-amateur': 0})
        self.assertEqual(cached_amateur_events(db)['nv-usab'], cache['nv-usab'])
        self.assertNotIn(path.encode(), client.get('/regional/mma?state=nv').data)
        self.assertIn('Cancelled', BeautifulSoup(client.get(path).data, 'html.parser').get_text())

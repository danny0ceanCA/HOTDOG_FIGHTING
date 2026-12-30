from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from finish_results import registry_results
from nationwide import STATES, promoter_cards, registry_card


class NationwideLocationTests(TestCase):
    def registry(self, address):
        entry = ('https://combatreg.com/events/Local-Fights', 'mma', date(2027, 1, 8), 'Local Fights')
        html = f'<table><tr><th>Location:</th><td>{address}</td></tr></table>'
        with patch('nationwide.fetch_html', return_value=html):
            return registry_card(entry)

    def test_registry_reads_all_states_with_explicit_country(self):
        for code, state in STATES.items():
            with self.subTest(state=state):
                for address in (f'Arena, {state} United States', f'Arena, {code.upper()}, USA'):
                    self.assertEqual(self.registry(address)['state'], code)
        for address, code in (
            ('Virginia Arena, Charleston, West Virginia 25301, United States', 'wv'),
            ('Arena, Portland, OR 97201-1234, U.S.A.', 'or'),
            ('Arena, Boise,ID 83702, US', 'id'),
            ('Arena, Detroit, Michigan, 48201 United States of America', 'mi'),
        ):
            with self.subTest(address=address):
                self.assertEqual(self.registry(address)['state'], code)

    def test_registry_rejects_missing_country_and_ambiguous_locations(self):
        for address in ('Arena, Springfield, IL', 'Arena, Ontario, CA 91761, Canada',
                        'Washington Arena, Vancouver, BC, United States', 'Arena in United States',
                        'Arena, Washington, DC 20001, USA', 'Arena, Oklahoma City, United States'):
            with self.subTest(address=address):
                self.assertIsNone(self.registry(address))

    def test_registry_results_require_same_state_as_listing(self):
        address = 'Arena, Charleston, WV 25301, United States'
        card = self.registry(address)
        html = f'''<title>Local Fights MMA Event Results</title>
            <table><tr><th>Name:</th><td>Local Fights</td></tr>
            <tr><th>Date/Time:</th><td>January 8, 2027</td></tr>
            <tr><th>Location:</th><td>{address}</td></tr></table>
            <div class="event--basic-fight">
            <a href="/fighters/a">First Fighter</a><a href="/fighters/b">Second Fighter</a>
            <div class="col-sm-10">First Fighter defeated Second Fighter by KO at 01:22 of Round 1</div>
            </div>'''
        self.assertTrue(registry_results(BeautifulSoup(html, 'html.parser'), card))
        self.assertIsNone(registry_results(BeautifulSoup(html, 'html.parser'), dict(card, state='va')))

    def promoter_dates(self, state, start, zone=None):
        event = dict(name='Local MMA', startDate=start, location=dict(
            name='Local Arena', address=dict(addressRegion=state, addressCountry='US')))
        event['@type'] = 'SportsEvent'
        if zone:
            event['eventSchedule'] = {'scheduleTimezone': zone}
        html = f'<script type="application/ld+json">{json.dumps(event)}</script>'
        return [card['date'] for card in promoter_cards(None, 'Promoter', 'https://example.org/', html=html)]

    def test_evening_utc_events_use_the_venue_day_in_every_state(self):
        for state in STATES:
            with self.subTest(state=state):
                self.assertEqual(self.promoter_dates(state, '2027-01-01T02:00:00Z'), ['2026-12-31'])
        self.assertEqual(self.promoter_dates('NY', '2027-07-01T04:30:00Z'), ['2027-07-01'])
        self.assertEqual(self.promoter_dates('NY', '2027-01-01T04:30:00Z'), ['2026-12-31'])
        self.assertEqual(self.promoter_dates('HI', '2027-07-01T09:30:00+00:00'), ['2027-06-30'])

    def test_split_zones_require_enough_evidence_to_resolve_midnight(self):
        start = '2027-01-01T05:30:00Z'
        self.assertEqual(self.promoter_dates('TN', start), [])
        self.assertEqual(self.promoter_dates('TN', start, 'America/New_York'), ['2027-01-01'])
        self.assertEqual(self.promoter_dates('TN', start, 'America/Chicago'), ['2026-12-31'])
        self.assertEqual(self.promoter_dates('TN', start, 'Pacific/Honolulu'), [])
        for start in ('2027-01-01', '2027-01-01T00:30:00', '2027-01-01T23:30:00-06:00'):
            self.assertEqual(self.promoter_dates('TN', start), ['2027-01-01'])

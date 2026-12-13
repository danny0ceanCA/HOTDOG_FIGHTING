from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from nationwide import NationwideStore, promoter_cards, scan
from regional_calendar_readers import (
    SOCA_SCHEDULE, already_listed, fury_cards, new_jersey_cards, soca_cards,
)
from regional_mma_sources import MMA_DETAIL_INDEXES, event_detail_urls


class CalendarReaderTests(unittest.TestCase):
    def test_soca_confirms_event_date_and_skips_out_of_window_details(self):
        def entry(day):
            return f'''<a href="/events/fight-club-oc-{day}/" class="upcoming-event-card">
                <h2 class="upcoming-event-card-title">Fight Club OC</h2>
                <p class="upcoming-event-card-date">February {day}, 2027</p></a>'''

        detail = '''<h1>Fight Club OC</h1><p>Boxing &amp; MMA</p>
            <span class="event-info-label">Fight Night</span>
            <span class="event-info-value">Thursday<br>February 11, 2027</span>
            <span class="event-info-label">Venue</span><span class="event-info-value">The Hangar</span>
            <span class="event-info-label">City</span><span class="event-info-value">Costa Mesa, CA</span>'''
        pages = {SOCA_SCHEDULE: entry(11) + entry(16), 'https://socafights.com/events/fight-club-oc-11/': detail}
        card, = soca_cards(pages.__getitem__, '2026-12-12', '2027-02-13')
        self.assertEqual(card['slug'], 'ca-fight-club-oc-2027-02-11')
        self.assertEqual(card['venue'], 'The Hangar, Costa Mesa, CA')
        pages[card['url']] = detail.replace('11, 2027', '10, 2027')
        with self.assertRaises(ValueError):
            list(soca_cards(pages.__getitem__, '2026-12-12', '2027-02-13'))

    def test_fury_uses_only_verified_texas_addresses_and_keeps_existing_registry(self):
        section = '''<section class="wixui-column-strip"><h4>fury fc 128</h4>
            <p>SUN JAN 24 2027</p><span>\u200b</span><p>IMAGEN VENUES</p>
            <p>Eastex Fwy, Houston, TX 77039</p></section>'''
        card, = fury_cards(section + section.replace(', TX ', ', LA ') + section.replace('SUN', 'POSTPONED SUN'))
        self.assertEqual((card['name'], card['date']), ('Fury FC 128', '2027-01-24'))
        registry = dict(card, name='Fury Fighting Championship 128', url='https://combatreg.com/events/128')
        self.assertTrue(already_listed(card, {'existing': ('mma', registry)}))
        self.assertFalse(already_listed(card, {'existing': ('mma', dict(registry, date='2027-02-01'))}))

    def test_nj_omits_cancelled_results_and_undetermined_venues(self):
        row = '''<p><strong>03.06.27<br></strong>(<i>amateur mma</i>)<br>
            CFFC<br>Promoter Name<br>Hard Rock<br>Atlantic City</p>'''
        cards = list(new_jersey_cards(row + row.replace('CFFC', 'CANCELED') +
                                      row.replace('CFFC', 'RESULTS') + row.replace('Hard Rock', 'Location TBD')))
        self.assertEqual(len(cards), 1)
        self.assertEqual((cards[0]['date'], cards[0]['name'], cards[0]['venue']),
                         ('2027-03-06', 'CFFC', 'Hard Rock, Atlantic City, NJ'))
        self.assertTrue(cards[0]['listing_only'])

    def test_event_time_is_local_and_contact_must_match_promoter(self):
        org = {'@type': 'SportsOrganization', '@id': 'https://example.org/#org',
               'email': 'info@example.org', 'legalName': 'Crown Fighting Championships'}
        event = {'@type': 'SportsEvent', 'name': 'CFC 18 MMA', 'startDate': '2027-02-21T01:00:00+00:00',
                 'organizer': {'@id': org['@id']}, 'location': {'name': 'Arena', 'address': {'addressRegion': 'UT'}}}

        def read():
            html = f'<script type="application/ld+json">{json.dumps([org, event])}</script>'
            card, = promoter_cards('ut', org['legalName'], 'https://example.org/event', html=html)
            return card

        self.assertEqual(read()['date'], '2027-02-20')
        self.assertEqual(read()['organizer_email'], 'info@example.org')
        event['organizer'] = {'@id': 'https://example.org/#other'}
        self.assertEqual(read()['organizer_email'], '')
        del event['organizer']
        self.assertEqual(read()['organizer_email'], 'info@example.org')

    def test_firepower_resolves_only_mma_events_and_avoids_camo_duplicates(self):
        state, label, url, path, series = next(row for row in MMA_DETAIL_INDEXES if row[1] == 'FXC')
        html = '''<a href="/e/west-coast-fighting-new-blood-mma-tickets-123?aff=abc"></a>
            <a href="/e/fxc-strikers-2-tickets-123"></a>'''
        link, = event_detail_urls(url, path, html)
        event = {'@type': 'SocialEvent', 'name': 'West Coast Fighting: New Blood - MMA', 'startDate': '2027-01-30',
                 'location': {'name': 'Fairgrounds', 'address': {'addressRegion': 'CA'}}}
        detail = f'<script type="application/ld+json">{json.dumps(event)}</script>'
        card, = promoter_cards(state, label, link, mma_names=series, html=detail)
        camo = dict(card, name='FXC MMA', url='https://camomma.org/events/fxc')
        self.assertTrue(already_listed(card, {'current': ('mma', camo)}))

    def test_retry_only_reads_requested_source_and_skips_retired_duplicates(self):
        directory = self.enterContext(TemporaryDirectory())
        store = NationwideStore(Path(directory) / 'calendar.db', sqlite=True)
        store.initialize()
        fetch = Mock(return_value='''<p>03.06.27<br>(pro mma)<br>Ring of Combat<br>Arena<br>Atlantic City</p>''')
        with patch('nationwide.fetch_html', fetch):
            for retired in ('ca: CAMO amateur MMA calendar and cards', 'wa: Combat Games',
                            'mn: Legacy Fighting Alliance', 'or: Oregon State Athletic Commission results'):
                self.assertFalse(scan(store, today=date(2026, 12, 12), only_source=retired))
            fetch.assert_not_called()
            self.assertTrue(scan(store, today=date(2026, 12, 12),
                                 only_source='nj: New Jersey State Athletic Control Board schedule and results'))
        fetch.assert_called_once()
        self.assertEqual(len(store.cards('nj')), 1)

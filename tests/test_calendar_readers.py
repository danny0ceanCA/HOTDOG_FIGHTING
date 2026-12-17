from datetime import date
import gzip
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from nationwide import NationwideStore, promoter_cards, public_lineup, scan
from regional_calendar_readers import (
    SOCA_SCHEDULE, already_listed, fury_cards, nebraska_cards, new_jersey_cards, soca_cards,
)
from regional_mma_sources import MMA_DETAIL_INDEXES, event_detail_urls
from ufc_events import fetch_html


class CalendarReaderTests(unittest.TestCase):
    def test_compressed_calendar_is_bounded_after_decoding(self):
        for content in (b'venue schedule', b'x' * (4 * 1024 * 1024 + 1)):
            response = BytesIO(gzip.compress(content))
            response.headers = {'Content-Encoding': 'gzip'}
            with patch('ufc_events.urlopen', return_value=response):
                if len(content) > 100:
                    with self.assertRaisesRegex(ValueError, 'size limit'):
                        fetch_html('https://example.org/')
                else:
                    self.assertEqual(fetch_html('https://example.org/'), 'venue schedule')

    def test_nebraska_pairs_only_current_dated_promoter_bouts(self):
        tile = '''<div class="event-tile-contain">
            <div class="date">01/15/27</div><div class="event-type">Pro/Am MMA</div>
            <div class="event-title">Dynasty Combat Sports</div><div class="building">Arena</div>
            <div class="city">Ralston, NE 68127</div><div class="event-link"><a href="/dynasty-1">More</a></div>
            </div>'''
        card, = nebraska_cards('<main>' + tile + tile.replace('NE 68127', 'IL 60007') +
                               tile.replace('Pro/Am MMA', 'Kickboxing') + '</main>')
        self.assertEqual(card['date'], '2027-01-15')
        row = '''<div class="dcs-bout-row"><div class="dcs-bout-row__corner">
            <span class="dcs-bout-row__name">Ari Hill</span></div><span class="dcs-bout-row__vs">VS</span>
            <div class="dcs-bout-row__corner"><span class="dcs-bout-row__name">Sam Cruz</span></div></div>'''
        page = f'''<section class="pk-hero"><h1>Dynasty Combat Sports 113</h1>
            January 15, 2027 · Arena · Ralston, NE</section>{row}
            <section id="card"><span class="pk-eyebrow">January 15, 2027</span><h2>Fight card</h2>
            {row}{row.replace('Ari Hill', 'TBD')}</section>'''
        with patch('nationwide.fetch_html', return_value=page):
            self.assertEqual(public_lineup(card['slug'], card), [('Ari Hill', 'Sam Cruz', 'MMA')])
            self.assertIsNone(public_lineup(card['slug'], dict(card, date='2027-02-27')))

    def test_switched_reader_preserves_scan_key_and_rejects_unspecified_sport(self):
        directory = self.enterContext(TemporaryDirectory())
        store = NationwideStore(Path(directory) / 'calendar.db', sqlite=True)
        store.initialize()
        html = '''<div id="section-next-event-details"><h3>January 10, 2027</h3>
            <h3>Rhodes, Cranston, RI</h3></div>'''
        with patch('nationwide.fetch_html', return_value=html) as fetch:
            self.assertTrue(scan(store, today=date(2026, 12, 17), only_source='mma: ASAP Fight League'))
            self.assertFalse(store.cards())
            self.assertEqual(store.scans()[0][2], 'unconfirmed-sport')
            fetch.return_value = 'Date and venue to be announced'
            self.assertTrue(scan(store, today=date(2026, 12, 17), only_source='mma: X-1 World Events'))
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(store.scans()[1][2:], ('checked', 0))

    def test_matching_promoter_aliases_deduplicate_only_within_sport_and_day(self):
        incoming = dict(name='Texas Fight Corp', date='2026-12-19', state='tx', category='mma', url='schedule')
        existing = dict(incoming, name='Texas Fight League 7', url='promoter')
        self.assertTrue(already_listed(incoming, {'tx-card': ('mma', existing)}))
        self.assertFalse(already_listed(incoming, {'tx-card': ('boxing', existing)}))
        self.assertFalse(already_listed(incoming, {'tx-card': ('mma', dict(existing, date='2026-12-20'))}))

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

import json
from unittest import TestCase

from mma_gap_sources import HTML_SCHEDULE_SOURCES, html_schedule_cards, registry_commission_cards


class CommissionSchedules(TestCase):
    def setUp(self):
        self.reader = next(r for r in HTML_SCHEDULE_SOURCES if r[0] == 'wy')
        self.selected = (f'<select name="commission"><option selected value="{self.reader[2]}">'
                         'Wyoming Combat Sports Commission</option></select>')
        self.detail = 'https://combatreg.com/events/Test-Card:fe51bf80-b890-452e-aeec-e900476fc862'

    def listing(self, state='Wyoming', title='Test Card'):
        data = dict(name=title, url=self.detail, startDate='2027-02-11T18:00:00+00:00',
                    location=dict(name='Test Arena', address=dict(addressRegion=state, addressLocality='Test City')))
        data['@type'] = 'SportsEvent'
        return (f'<tr><td>02/11/2027</td><td>Hybrid</td><td><a href="{self.detail}">{title}</a></td>'
                f'<td></td><script type="application/ld+json">{json.dumps(data)}</script></tr>')

    def table(self, *rows):
        return self.selected + '<table id="event-search"><tbody>' + ''.join(rows) + '</tbody></table>'

    def test_commission_is_not_the_venue_state_and_duplicates_are_collapsed(self):
        self.assertEqual(html_schedule_cards(*self.reader, self.table(self.listing('Montana'))), [])
        row = self.listing()
        card, = html_schedule_cards(*self.reader, self.table(row, row))
        self.assertEqual(card['slug'], 'registry-' + self.detail.rsplit(':', 1)[1])
        self.assertEqual((card['date'], card['category'], card['venue']),
                         ('2027-02-11', 'mma', 'Test Arena, Test City, WY'))

    def test_only_the_correct_commission_can_confirm_an_empty_schedule(self):
        page = self.selected + '<p>No event(s)</p>'
        self.assertEqual(html_schedule_cards(*self.reader, page), [])
        for state, code in (('wa', 'WDPA'), ('az', 'ASBC'), ('oh', 'OHAC')):
            url = self.reader[2].replace('WCSC', code)
            self.assertEqual(registry_commission_cards(state, 'Commission', url, page.replace('WCSC', code)), [])
            with self.assertRaises(ValueError):
                registry_commission_cards(state, 'Commission', url, page)
        for bad in (self.selected, self.table(), '<p>No event(s)</p>', '<h1>Announcements</h1>'):
            with self.assertRaises(ValueError):
                html_schedule_cards(*self.reader, bad)

    def test_bad_rows_cannot_replace_a_good_scan(self):
        row = self.listing()
        for bad in (row.replace('02/11/', '02/12/'), row.replace('combatreg.com', 'example.org'),
                    row.replace('Wyoming', ''), row + self.listing(title='Conflicting Card')):
            with self.assertRaises(ValueError):
                html_schedule_cards(*self.reader, self.table(bad))

    def test_alaska_uses_matched_registry_venue_if_ticket_card_drops_off(self):
        reader = next(r for r in HTML_SCHEDULE_SOURCES if r[3] == 'solid-rock')
        html = '<script type="module" src="/assets/index-123.js"></script>'
        bundle = ('"Next Event: Solid As A Rock FC 32: Roses And Rage • Saturday, February 6th • Fairbanks, Alaska"'
                  ' "MMA" "SOLID AS A ROCK FC 32" "Roses And Rage" "Saturday, February 6th, 2027"')
        title = 'Solid as a Rock Fighting Championship 32: Roses and Rage'
        registry = f'''<div class="event--upcoming-events"><h4>Upcoming Events</h4>
            <a class="event--upcoming-event-title" href="{self.detail}">Feb 6, 2027, {title}</a></div>
            <table><tr><th>Name:</th><td>{title}</td></tr>
            <tr><th>Date/Time:</th><td>February 06, 2027 7:00 PM</td></tr>
            <tr><th>Location:</th><td>Carlson Center Arena<br>Fairbanks, Alaska United States</td></tr></table>'''

        def read(page):
            def fetch(url):
                if url.endswith('.js'):
                    return bundle
                if url == 'https://tkotix.com/mma/':
                    return '<div id="tko-grid-mma"></div>'
                self.assertTrue(url.startswith('https://combatreg.com/events/'))
                return page
            return html_schedule_cards(*reader, html, fetch=fetch)

        card, = read(registry)
        self.assertEqual((card['name'], card['venue']), (title, 'Carlson Center Arena, Fairbanks, AK'))
        for bad in ('February 06', 'Fairbanks', 'Upcoming Events', 'Roses and Rage'):
            with self.assertRaises(ValueError):
                read(registry.replace(bad, 'Wrong'))

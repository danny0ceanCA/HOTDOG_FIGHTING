from unittest import TestCase

from fight_for_it import SCHEDULE, cards


def event(number='31', day='Saturday, February 20, 2027', city='Greenville, SC'):
    return f'''<div class="card event-row">
      <div class="event-info">
        <div class="event-code">FFI{number}</div>
        <h2 class="event-name">FIGHT FOR IT {number}</h2>
        <div class="event-meta">
          <div class="event-meta-block"><strong>{day}</strong><span>4:00 PM</span></div>
          <div class="event-meta-block"><strong>Phillis Wheatley Center</strong><span>{city}</span></div>
        </div>
      </div>
      <div class="event-actions"><a href="https://store.atlanticmma.com/">Tickets</a></div>
    </div>'''


def read(*rows):
    return cards('nc', 'Fight For It', SCHEDULE, '<div class="event-list">' + ''.join(rows) + '</div>')


class FightForItTests(TestCase):
    def test_venue_controls_state_and_ticket_evidence_matches_each_number(self):
        shows = read(event(), event('32', 'Saturday, March 20, 2027'), event('33', 'Saturday, April 24, 2027'), event())
        self.assertEqual([(card['slug'], card['date'], card['state']) for card in shows], [
            ('sc-fight-for-it-31', '2027-02-20', 'sc'), ('sc-fight-for-it-32', '2027-03-20', 'sc'),
            ('sc-fight-for-it-33', '2027-04-24', 'sc')])
        for card, suffix in zip(shows, ('xxxi', 'xxxii', 'xxxiii')):
            self.assertEqual(card['ticket_url'], 'https://store.atlanticmma.com/products/fight-for-it-' + suffix)
            self.assertEqual(card['url'], SCHEDULE)
            self.assertEqual(card['category'], 'mma')

    def test_new_show_requires_explicit_sport_not_a_venue_or_another_listing(self):
        new = event('34', 'Saturday, May 22, 2027', 'Hickory, NC').replace('Phillis Wheatley Center', 'Atlantic MMA')
        with self.assertLogs('fight_for_it', level='WARNING'):
            with self.assertRaisesRegex(ValueError, 'Unconfirmed event sport'):
                read(new)
            self.assertEqual(read(event(), new), read(event()))
        card, = read(new.replace('FIGHT FOR IT 34', 'Fight For It 34: MMA'))
        self.assertEqual((card['state'], card['date'], card['ticket_url']), ('nc', '2027-05-22', ''))

    def test_rejects_date_or_venue_drift_and_malformed_records(self):
        for bad in [event().replace('2027', '2028'), event().replace(', 2027', ''),
                    event().replace('FFI31', 'FFI33'), event().replace('store.atlanticmma.com', 'example.org'),
                    event(city='Greenville, NC'), event('31', 'Saturday, February 27, 2027')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read(bad)

    def test_empty_calendar_requires_evidence(self):
        self.assertEqual(read('No upcoming events.'), [])
        self.assertEqual(read(event().replace('FIGHT FOR IT 31', 'FIGHT FOR IT 31 – Cancelled')), [])
        for html in ('', '[ffi_events]', 'temporarily unavailable'):
            with self.assertRaises(ValueError):
                read(html)

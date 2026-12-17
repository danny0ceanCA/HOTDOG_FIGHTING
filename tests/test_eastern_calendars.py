import ssl
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from eastern_calendars import READERS, URLS, missouri_document, missouri_rows


class EasternCalendarTests(TestCase):
    @patch('eastern_calendars.fetch_document')
    def test_missouri_rejects_unknown_issuer_and_does_not_retry_wrong_hostname(self, fetch):
        error = ssl.SSLCertVerificationError()
        error.verify_code = 20
        fetch.side_effect = [URLError(error), b'unexpected certificate']
        with self.assertRaisesRegex(ValueError, 'issuer'):
            missouri_document()
        self.assertEqual(fetch.call_count, 2)
        error.verify_code = 62
        fetch.side_effect = URLError(error)
        with self.assertRaises(URLError):
            missouri_document()
        self.assertEqual(fetch.call_count, 3)

    def test_missouri_reads_sports_under_their_own_date_and_skips_wrestling(self):
        page = '''January 23, 2027
        Saturday
        7:30 PM - 10:30 PM MMA - Ameristar Casino - Shamrock Promotions - 7:30pm -- St. Louis, MO
        February 20, 2027
        7:00 PM - 10:00 PM Wrestling - Shrine Mosque - Local Promotions - 7:00pm -- Springfield, MO
        7:30 PM - 10:30 PM MMA - Ameristar Casino - Shamrock Promotions - 7:30pm -- Kansas City, MO'''
        cards = list(missouri_rows([page]))
        self.assertEqual([card['date'] for card in cards], ['2027-01-23', '2027-02-20'])
        with self.assertRaises(ValueError):
            list(missouri_rows(['No readable schedule']))

    @patch('eastern_calendars.fetch_source')
    def test_sparta_requires_venue_date_and_promoter(self, fetch):
        label = 'Sparta Sports and Entertainment'
        html = '''<article class="tribe-events-calendar-list__event"><h4>
            <a href="https://nationalwesterncenter.com/event/sparta-115/">Sparta 115</a></h4>
            <span class="tribe-event-date-start">February 5, 2027</span>
            <span class="tribe-events-calendar-list__event-venue-title">Livestock Center CoBank Arena</span>
            <span class="tribe-events-calendar-list__event-venue-address">4850 Drive, Denver, CO, United States</span>
            </article>'''
        fetch.return_value = ('', '<h2>Sparta 115</h2>February 5, 2027<a href="https://www.spartase.com/">Site</a>')
        card, = READERS[label]('co', label, URLS[label], html)
        self.assertEqual(card['date'], '2027-02-05')
        with self.assertRaises(ValueError):
            list(READERS[label]('co', label, URLS[label], html.replace('February 5', 'February 6')))

    def test_unrecognized_html_is_not_an_empty_calendar(self):
        for label, reader in READERS.items():
            with self.subTest(label=label), self.assertRaises(ValueError):
                list(reader('fl', label, 'https://example.com/', '<p>Check back soon</p>'))

    def test_only_an_explicit_empty_ticket_group_is_accepted(self):
        label = 'Gamebred Fighting Championship tickets'
        reader = READERS[label]
        html = '<h1>Gamebred Fighting Championship</h1><p>No active events found for this group.</p>'
        self.assertEqual(reader('fl', label, 'https://nitrotickets.com/gamebred', html), [])
        with self.assertRaises(ValueError):
            reader('fl', label, 'https://nitrotickets.com/gamebred', html.replace('Gamebred', 'Other'))

    def test_combat_night_city_schedule_excludes_unverified_locations(self):
        html = """
        <li class="s27-i"><span class="s27-c"><span>Sat, Jan 23, 2027: </span>Orlando</span></li>
        <li class="s27-i"><span class="s27-c">Jan 30, 2027: San Jose</span></li>"""
        label = 'Combat Night'
        card, = READERS[label]('fl', label, 'https://www.combatnight.com/', html)
        self.assertEqual((card['venue'], card['date']), ('Orlando, FL', '2027-01-23'))
        self.assertTrue(card['listing_only'])

    def test_venue_calendar_preserves_local_dates_and_ignores_concerts(self):
        label = 'Treasure Island Resort & Casino'
        html = """
        <div class="event-list">
          <a class="event-item" href="https://www.ticasino.com/events/show">
            <h3 class="event-item__heading">THRONE MMA</h3>
            <time datetime="2027-03-05CST19:00:00"></time>
            <ul class="event-item__list"><li class="li-marker">Island Event Center</li></ul>
          </a>
        </div>"""
        page = html + html.replace('THRONE MMA', 'Concert')
        card, = READERS[label]('mn', label, 'https://www.ticasino.com/events/', page)
        self.assertEqual((card['name'], card['date']), ('THRONE MMA', '2027-03-05'))

    def test_ohio_requires_the_dated_promotion_and_address_together(self):
        label = 'Caged Thunder'
        row = """
        <div class="icon-box-body"><h3 class="title">Caged Thunder 43</h3>
        <p class="icon-box-description">2/6/2027<br>Hall<br>Akron, OH 44319</p></div>"""
        card, = READERS[label]('oh', label, 'https://example.com/', row + row.replace('OH', 'PA'))
        self.assertEqual((card['state'], card['date']), ('oh', '2027-02-06'))

    def test_247_requires_mma_and_promoter_ticket_link(self):
        label = '247 Fighting Championships'
        row = """
        <div class="event desktop"><div class="event-card">
          <div class="main-title-hover">247 MMA at the Venue 9</div>
          <div class="date-info">Sat Jan 30, 2027 January</div>
          <a href="https://www.tixr.com/groups/247fighting/events/fight">Tickets</a>
        </div></div>"""
        html = row + row.replace('MMA', 'Grappling') + row.replace('247fighting', 'another')
        card, = READERS[label]('pa', label, URLS[label], html)
        self.assertEqual(card['date'], '2027-01-30')

    @patch('eastern_calendars.fetch_source')
    def test_cage_fury_uses_actual_ticket_state_once(self, fetch):
        label = 'Cage Fury Fighting Championships'
        row = '<div class="sqs-col-3"><a href="/tickets/cage-fury-164-mma-fights">CFFC</a></div>'
        fetch.return_value = ('', """
          <h1 class="ProductItem-details-title">CFFC 164 Tickets</h1>
          <h2>January 29th, 2027</h2>
          <p>VENUE: Hard Rock<br>Gary, IN 46406</p>""")
        card, = READERS[label]('nj', label, 'https://cffc.tv/', row + row)
        self.assertEqual((card['state'], card['date']), ('in', '2027-01-29'))
        fetch.assert_called_once()

    @patch('eastern_calendars.fetch_source')
    def test_iskaworld_matches_location_and_date_to_detail_page(self, fetch):
        label = 'ISKA sanctioner event listings'
        row = """
        <article class="event-card"><a href="/events/card/"><h2>Battle 2</h2>
          <div class="world-news-card-meta"><time>February 13, 2027</time>Amateur MMA</div>
          <p class="event-card-location">Jordan, United States</p></a></article>"""
        fetch.return_value = ('', """
          <header class="event-detail-header"><h1>Battle 2</h1>Amateur MMA</header>
          <article class="world-news-article-body">
            <p>Battle 2 is scheduled for February 13, 2027, at Arena in Jordan, New York.</p>
          </article>""")
        html = row + row.replace('13,', '14,') + row.replace('Jordan', 'Miami')
        card, = READERS[label]('fl', label, 'https://iskaworldhq.com/events/', html)
        self.assertEqual((card['state'], card['venue']), ('ny', 'Arena, Jordan, NY'))

    @patch('eastern_calendars.fetch_source')
    def test_boxlab_uses_host_state_only_when_both_dates_and_card_numbers_agree(self, fetch):
        label = 'BoxLab Promotions'
        url = 'https://www.boxlabpromotions.com/new-events-1'
        event = """
          <article class="eventlist-event--upcoming">
            <a class="eventlist-title-link" href="/new-events-1/mvp-08">MVP-08 on ESPN!</a>
            <time class="event-date">February 5, 2027</time>
          </article>"""
        fetch.return_value = ('', """
          <div class="event-card event-upcoming event-boxing">
            <a href="https://www.mostvaluablepromotions.com/event/mvpw-08/">Details</a>
            <p>MVPW 08 - Jones vs Hermans</p><h2>FRIDAY - FEBRUARY 5, 2027</h2>
            <p>📍 AVA Amphitheater, Tucson, AZ</p>
          </div>""")
        html = event + event.replace('MVP-08', 'MVP-09') + event.replace('5, 2027', '6, 2027')
        card, = READERS[label]('fl', label, url, html)
        self.assertEqual((card['state'], card['category']), ('az', 'boxing'))
        self.assertEqual(card['lineup_sources'], [(label, url + '/mvp-08')])
        fetch.assert_called_once()

    @patch('eastern_calendars.fetch_source')
    def test_fac_requires_matching_public_announcement_and_countdown(self, fetch):
        label = 'Fighting Alliance Championship'
        url = 'https://facmma.com/events'
        html = """
          <meta name="description" content="FAC 37 arrives December 12, 2026 at Cable Dahmer Arena.">
          <script type="module" src="/assets/index-123.js"></script>"""
        fetch.return_value = ('', '''const event = {name:"FAC 37",dateLabel:"December 12, 2026",
          venue:"Cable Dahmer Arena",city:"Independence, MO",countdownIso:"2026-12-12T19:00:00-06:00"}''')
        card, = READERS[label]('mo', label, url, html)
        self.assertEqual(card['date'], '2026-12-12')
        with self.assertRaises(ValueError):
            list(READERS[label]('mo', label, url, html.replace('December 12', 'December 15')))

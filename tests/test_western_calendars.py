import json
from unittest import TestCase
from unittest.mock import patch

from regional_sources import REGIONAL_SOURCES
from western_calendars import READERS, URLS


def read(label, html):
    state, url = next((state, url) for state, sources in REGIONAL_SOURCES.items()
                      for name, url in (*sources.authority, *sources.promoters) if name == label)
    return list(READERS[label](state, label, URLS.get(label, url), html))


class WesternCalendarTests(TestCase):
    def test_elevate_requires_live_valid_texas_details_with_bounded_requests(self):
        row = '''<div class="list-box">
                 <a class="links" href="https://www.simpletix.com/e/elevate-mma-tickets-123">
                 <h4>Elevate MMA</h4><li class="event_date_time">2/12/2027 5:00 PM</li></a></div>'''
        archive = row.replace('<h4>', '<div class="red-label">Event is Over</div><h4>')
        detail = '''<h1 class="st_event_title">Elevate MMA</h1>
                    <ul class="st_event_basic_info"><li class="st_location"><p>ULH Event Center</p>
                    <span>Houston, </span><span>Texas </span><span>77060</span></li></ul>'''
        label = 'Elevate Fighting Championship'
        with patch('western_calendars.detail_html', return_value=detail) as fetch:
            self.assertEqual(read(label, f'<div id="showlist">{archive}</div>'), [])
            fetch.assert_not_called()
            entries = ''.join(row.replace('123', str(number)) for number in range(15))
            cards = read(label, f'<div id="showlist">{entries}</div>')
            self.assertEqual(fetch.call_count, 12)
            self.assertEqual(cards[0]['date'], '2027-02-12')
            self.assertIn('Houston', cards[0]['venue'])
        with patch('western_calendars.detail_html', return_value=detail.replace('Texas', 'Florida')):
            self.assertEqual(read(label, f'<div id="showlist">{row}</div>'), [])

    def test_missing_calendar_is_reported(self):
        for label in READERS:
            with self.subTest(label=label), self.assertRaises(ValueError):
                read(label, '<h1>Welcome</h1>')

    def test_559_literal_public_schedule_excludes_old_results_and_offsite_scripts(self):
        bundle = ('[{id:130,name:"559 Fights 130",subtitle:"Amateur MMA",date:"January 8, 2027",'
                  'venue:"Visalia Convention Center",location:"Visalia, CA",status:"ON SALE NOW"},'
                  '{id:129,name:"559 Fights 129",resultsUrl:"https://camomma.org/"}]')
        with patch('western_calendars.detail_html', return_value=bundle) as fetch:
            with self.assertRaises(ValueError):
                read('559 Fights', '<script type="module" src="https://other.example/assets/index-x.js"></script>')
            fetch.assert_not_called()
            card, = read('559 Fights', '<script type="module" src="/assets/index-v567.js"></script>')
            assert (card['name'], card['date']) == ('559 Fights 130', '2027-01-08')

    def test_tuff_n_uff_skips_results_and_out_of_state(self):
        row = '''<article class="tnu-event-card"><span>UPCOMING</span><time>January 3, 2027</time>
                 <h2>Tuff-N-Uff 160</h2><div class="tnu-event-card-meta"><strong>Theater</strong>
                 <span>Las Vegas, NV</span></div><a href="/event/160/">Details</a></article>'''
        assert read('Tuff-N-Uff', row.replace('UPCOMING', 'RESULTS')) == []
        assert read('Tuff-N-Uff', row.replace(', NV', ', CA')) == []
        assert read('Tuff-N-Uff', row)[0]['venue'] == 'Theater, Las Vegas, NV'

    def test_oregon_calendar_and_venue_agree_on_local_date_and_title(self):
        promoter, = read('Full Contact Fighting Federation',
                         '<h2>rumble at the roseland 137 saturday, February 20, 2027 - roseland theater in portland, or</h2>')
        url = 'https://roselandpdx.com/event/rumble-at-the-roseland-137/roseland-theater/portland-oregon/'
        title = 'Rumble At The Roseland #137'
        index = f'<div class="rhpSingleEvent"><a href="{url}"><h2 class="rhp-event__title--list">{title}</h2></a></div>'
        event = {'@type': 'Event', 'name': title, 'url': url, 'startDate': '2027-02-20T19:00:00-0800',
                 'location': {'name': 'Roseland Theater', 'address': '10 NW 6th Ave, Portland, Oregon'}}
        detail = f'<script type="application/ld+json">{json.dumps(event)}</script>'
        with patch('western_calendars.detail_html', return_value=detail):
            venue, = read('Roseland Theater', index)
            assert venue['date'] == promoter['date'] == '2027-02-20'
            assert venue['name'] == promoter['name']
            with self.assertRaises(ValueError):
                read('Roseland Theater', index.replace('137', '138'))

    def test_venue_schedule_uses_only_date_in_same_row(self):
        row = '''<div class="jet-listing-grid__item">
                 <h2><a href="/spokane-live-events/tfl-mma-11/">TFL MMA 11</a></h2>
                 <div class="jet-listing-dynamic-field__content">Feb 13, 2027</div></div>'''
        other = row.replace('TFL MMA 11', 'Other Act').replace('Feb 13', 'Feb 7')
        card, = read('Spokane Tribe Resort & Casino', other + row)
        assert card['date'] == '2027-02-13'
        assert read('Spokane Tribe Resort & Casino', other) == []

    def test_idaho_event_identity_comes_from_matching_arena_link(self):
        html = '''<div class="e-loop-item type-event"><h4>Front Street Fights 37</h4>
                  December 18, 2026<a href="/events/front-street-fights-37/">View</a></div>'''
        assert read('Front Street Fights', html)[0]['date'] == '2026-12-18'
        with self.assertRaises(ValueError):
            read('Front Street Fights', html.replace('37/', '38/'))

    def test_king_of_the_cage_reads_only_the_linked_idaho_venue(self):
        index = '<a href="https://www.cdacasino.com/event/king-of-the-cage-february/">Tickets</a>'
        detail = '''<h1>King of the Cage – February</h1>
                    <abbr class="tribe-events-start-date">February 11, 2027</abbr>
                    <li class="tribe-venue">Coeur d’Alene Casino Resort Hotel</li>
                    <span class="tribe-locality">Worley</span><abbr class="tribe-region">ID</abbr>'''
        with patch('western_calendars.detail_html', return_value=detail):
            assert read('King of the Cage', index)[0]['date'] == '2027-02-11'
        with patch('western_calendars.detail_html', return_value=detail.replace('>ID<', '>NV<')):
            with self.assertRaises(ValueError):
                read('King of the Cage', index)

    def test_peak_reads_upcoming_texas_event_only(self):
        html = '''<div data-framer-name="Upcoming"><div data-framer-name="Info Stack">
                  <div data-framer-name="Event Name">PFC 56</div>
                  <div data-framer-name="Date">Jan 23, 2027, 5:00 PM</div>
                  <div data-framer-name="Location">Fifth Third Arena | Frisco, TX</div>
                  </div><a href="./events/pfc-56">View Event</a></div>'''
        card, = read('Peak Fighting Championship', html + html.replace('Upcoming', 'Previous'))
        assert card['name'] == 'Peak Fighting Championship 56'
        assert read('Peak Fighting Championship', html.replace(', TX', ', CA')) == []

    def test_texas_commission_feed_skips_cancelled_other_sports_and_results(self):
        csv = '''DATE,PROMOTER,CATEGORY,LOCATION,RESULTS,NOTES
12/19/2026, First, Amateur MMA, Brownsville,,
12/20/2026, Second, Boxing, Austin,,
12/21/2026, Third, MMA, Austin,, Canceled
12/22/2026, Fourth, Kickboxing, Houston,,
12/23/2026, Fifth, MMA, Houston, results.pdf,
    '''
        with patch('western_calendars.detail_html', return_value=csv):
            cards = read('Texas Department of Licensing and Regulation events', '<main><div id="mma-events"></div></main>')
            assert [(card['name'], card['category']) for card in cards] == [('First', 'mma'), ('Second', 'boxing')]
            assert all(card['listing_only'] for card in cards)

import unittest

from mma_gap_sources import HTML_SCHEDULE_SOURCES, html_schedule_cards
from regional_mma_sources import rdc_cards


def read(reader, html, pages=None):
    source = next(row for row in HTML_SCHEDULE_SOURCES if row[3] == reader)
    return html_schedule_cards(*source, html, fetch=(pages or {}).__getitem__)


class GapRepairs(unittest.TestCase):
    def test_rdc_uses_title_and_dated_address_in_same_block(self):
        html = '''<div class="rich-text__blocks"><h2 class="rich-text__heading">RDC 30 – Tickets On Sale Now</h2>
            <div class="rich-text__text"><p>January 23, 2027 | Hot Springs Convention Center<br/>
            134 Convention Blvd, Hot Springs, AR 71901<br/>Doors Open: 5:00 PM</p></div>
            <a href="/pages/tickets">Buy tickets</a></div>'''
        card, = rdc_cards(html)
        self.assertEqual((card['name'], card['date'], card['venue']), ('RDC 30', '2027-01-23', 'Hot Springs Convention Center'))
        with self.assertRaises(ValueError):
            list(rdc_cards(html.replace('Tickets On Sale Now', 'Cancelled')))

    def test_mixed_xfn_requires_detail_confirming_date_venue_and_mma(self):
        html = '''<div class="events-list-row"><a class="el-name-link" href="/events/xfn-416">XFN 416</a>
            <div class="el-date">Friday, February 26, 2027</div>
            <div class="el-location">Casino — Tulsa, OK</div></div>'''
        detail = '''<h2 id="hlEventName">XFN 416</h2><span id="hlDate">Friday, February 26, 2027</span>
            <span id="hlLocation">Casino — Tulsa, OK</span><p class="font_8">Boxing and MMA</p>'''
        url = 'https://www.xfnfighting.com/events/xfn-416'
        self.assertEqual(read('xfn', html, {url: detail})[0]['date'], '2027-02-26')
        for bad in (detail.replace('and MMA', ''), detail.replace('416', '417'), detail.replace('26,', '27,')):
            with self.assertRaises(ValueError):
                read('xfn', html, {url: bad})

    def test_alaska_requires_matching_public_venue_and_date(self):
        html = '<script type="module" src="/assets/index-123.js"></script>'
        data = '''"Next Event: Solid As A Rock FC 32: Roses And Rage • Saturday, February 6th • Fairbanks, Alaska"
            "MMA" "SOLID AS A ROCK FC 32" "Roses And Rage" "Saturday, February 6th, 2027"'''
        venue = '''<div id="tko-grid-mma"><div class="tko-card"><h2 class="tko-title">SAARFC 32: Roses and Rage</h2>
            <span class="tko-date">February 6, 2027</span><div class="tko-loc"><h4>Arena</h4><p>Fairbanks, AK</p></div></div></div>'''
        pages = {'https://solidasarockfcak.com/assets/index-123.js': data, 'https://tkotix.com/mma/': venue}
        self.assertEqual(read('solid-rock', html, pages)[0]['venue'], 'Arena, Fairbanks, AK')
        pages['https://tkotix.com/mma/'] = venue.replace('6, 2027', '7, 2027')
        with self.assertRaises(ValueError):
            read('solid-rock', html, pages)

    def test_south_dakota_distinguishes_approved_sports_from_meetings(self):
        html = '''<table><tr><th>Schedule of Approved Events</th></tr>
            <tr><th scope="col">Date</th><th scope="col">Type</th>
                <th scope="col">Location</th><th scope="col">Promoter</th></tr>
            <tr><td>Jan. 21, 2027</td><td>Boxing</td><td>Sioux Falls</td><td>15th Round Promotions</td></tr>
            <tr><td>Jan. 22, 2027</td><td>Meeting</td><td>Sioux Falls</td><td>Commission</td></tr></table>'''
        card, = read('south-dakota', html)
        self.assertEqual((card['category'], card['date']), ('boxing', '2027-01-21'))

    def test_venue_distinguishes_unreadable_schedule_from_non_fight_events(self):
        with self.assertRaises(ValueError):
            read('313', '<h1>Unavailable</h1>')
        html = '''<div class="eventList__wrapper"><div class="eventItem">
            <div class="title"><a href="/events/detail/123">Live Concert</a></div>
            <div class="date">Jan 15 / 2027</div><h5 class="location">Sound Board</h5></div></div>'''
        self.assertEqual(read('313', html), [])
        card, = read('313', html.replace('Live Concert', 'MotorCity Cage Night XXVII'))
        self.assertEqual(card['date'], '2027-01-15')

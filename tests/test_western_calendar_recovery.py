from unittest import TestCase
from unittest.mock import patch

from mountain_cards import CARDS
from regional_calendar_readers import already_listed
from regional_editorial import public_articles
from regional_event_aliases import REGIONAL_EVENT_ALIASES
from regional_sources import REGIONAL_SOURCES
from western_calendars import READERS, URLS


def read(state, label, html):
    url = dict(REGIONAL_SOURCES[state].promoters)[label]
    return list(READERS[label](state, label, URLS.get(label, url), html))


TUFF = '''<article class="tnue-card"><div class="tnue-body">
  <p class="tnue-meta">UPCOMING | January 24, 2027</p>
  <h3>Tuff-N-Uff 160</h3><p>Westgate Las Vegas International Theater, Las Vegas, NV</p>
  <a href="/event/tuff-n-uff-160/">Event Details</a></div></article>'''

RAGE = '''<section id="event-info"><div class="event-access-top">
  <span class="eyebrow">NEXT EVENT · STRATUS EVENT CENTER, PHOENIX</span>
  <h2>Kickboxing &amp; Muay Thai</h2><time datetime="2027-02-05">Friday, February 5, 2027</time></div>
  <dl class="event-access-facts"><div><dt>Venue</dt><dd>Stratus Event Center</dd></div></dl>
  <div class="event-access-details"><p>4344 W Indian School Rd<br>Phoenix, Arizona</p>
  <p>Giveaway <time datetime="2027-02-04">February 4, 2027</time></p></div>
  </section><footer>MMA, Muay Thai, Boxing</footer>'''

KOTC_INDEX = '<a href="https://www.cdacasino.com/event/king-of-the-cage-february/">Tickets</a>'
KOTC_DETAIL = '''<h1>King of the Cage – February</h1>
  <abbr class="tribe-events-start-date" title="2027-02-11">February 11</abbr>
  <li class="tribe-venue">Coeur d’Alene Casino Resort Hotel</li>
  <span class="tribe-locality">Worley</span><abbr class="tribe-region">ID</abbr>'''


class WesternCalendarRecoveryTests(TestCase):
    def test_current_tuff_layout_reuses_existing_card_and_stories(self):
        archived = TUFF.replace('UPCOMING', 'RESULTS').replace('160', '159')
        card, = read('nv', 'Tuff-N-Uff', TUFF + archived)
        self.assertEqual((card['date'], card['venue']), ('2027-01-24',
                         'Westgate Las Vegas International Theater, Las Vegas, NV'))
        alias = 'nv-mma-a9889adf20793c75936e'
        self.assertEqual(card['slug'], 'nv-event-bf6380e36cfa3a3ba9')
        self.assertEqual(REGIONAL_EVENT_ALIASES[alias], card['slug'])
        with patch('regional_editorial.ARTICLES_BY_EVENT',
                   {alias: {'guide': {}}, card['slug']: {'feature': {}}}):
            self.assertEqual(set(public_articles(card['slug'])), {'guide', 'feature'})

    def test_tuff_malformed_details_fail_and_non_nevada_cards_are_ignored(self):
        self.assertEqual(read('nv', 'Tuff-N-Uff', TUFF.replace(', NV', ', CA')), [])
        for bad in [TUFF.replace('uff-160/', 'uff-159/'), TUFF.replace('tnue-meta', 'unrelated'),
                    TUFF.replace('January 24', 'January 42'), TUFF.replace('/event/', 'https://bad.org/event/')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read('nv', 'Tuff-N-Uff', bad)

    def test_rage_requires_the_announced_sport_date_and_venue(self):
        for excluded in ('Kickboxing', 'Kick Boxing', 'Kick-Boxing'):
            self.assertEqual(read('az', 'Rage in the Cage', RAGE.replace('Kickboxing', excluded)), [])
        for sport in ('MMA', 'Boxing'):
            event = RAGE.replace('Kickboxing', sport)
            card, = read('az', 'Rage in the Cage', event)
            self.assertEqual((card['category'], card['date'], card['venue']),
                             (sport.lower(), '2027-02-05', 'Stratus Event Center, Phoenix, Arizona'))
            for bad in (event.replace('2027-02-05', '2027-02-04'), event.replace('Arizona', 'Nevada')):
                with self.assertRaises(ValueError):
                    read('az', 'Rage in the Cage', bad)
        with self.assertRaisesRegex(ValueError, 'Unconfirmed event sport'):
            read('az', 'Rage in the Cage', RAGE.replace('Kickboxing &amp; Muay Thai', 'Fight night'))

    def test_king_of_the_cage_uses_year_in_machine_date_and_avoids_existing_listing(self):
        with patch('western_calendars.detail_html', return_value=KOTC_DETAIL) as fetch:
            card, = read('id', 'King of the Cage', KOTC_INDEX * 2)
            fetch.assert_called_once()
        self.assertEqual(card['date'], '2027-02-11')
        known = {key: (c['category'], dict(c, name=c['title'])) for key, c in CARDS.items()}
        self.assertTrue(already_listed(card, known))
        for bad in (KOTC_DETAIL.replace('02-11', '02-18'), KOTC_DETAIL.replace('title=', 'data-unavailable=')):
            with patch('western_calendars.detail_html', return_value=bad), self.assertRaises(ValueError):
                read('id', 'King of the Cage', KOTC_INDEX)

    def test_front_street_requires_empty_marker_in_upcoming_fights_grid(self):
        html = '''<div class="e-con-inner"><h3>Upcoming Fights</h3>
          <div class="elementor-widget-loop-grid"><div class="e-loop-nothing-found-message"></div>
          </div></div>'''
        self.assertEqual(read('id', 'Front Street Fights', html), [])
        for bad in [html.replace('Upcoming Fights', 'Other shows'), html.replace('e-loop-nothing-found-message', '')]:
            with self.assertRaises(ValueError):
                read('id', 'Front Street Fights', bad)

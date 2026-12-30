from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader

from amateur_events import PACIFIC
from boxing_lineups import read_sheet
from app import create_app, register_event_discussions, register_fight_sheet, register_regional_polls
from mma_gap_sources import EMPTY_SCHEDULE_SOURCES, GAP_STRUCTURED_SOURCES, HTML_SCHEDULE_SOURCES, html_schedule_cards
from mma_discovery import allowed_url, fallback_cards, fetch_source
from promoter_lineups import BARE_INTENTIONS, COMBAT_ZONE_95, NFC_195
from fighter_brief_submission import register_brief_submission
from nationwide_store import STAFF_PEN_NAMES, worker_article
from nationwide import (
    DAY, STATES, NationwideStore, discover_gaps, editorial_request, existing_slug, process_one, public_lineup,
    matching_mma_card, promoter_cards, registry_links, research_briefs, save_scan, scan, searched_card, search_lineup,
    matching_tkotix_title, verified_tkotix_cards, wake_promoter_cards, wake_ready_articles,
)
from regional_mma_sources import (COMMISSION_TABLES, commission_cards, event_detail_urls,
                                  fightertix_cards, fightertix_lineup, rdc_cards)


class NationwideTests(TestCase):
    def test_worker_byline_follows_first_publication_and_survives_edits(self):
        for day, names in [('2026-12-20', ('Aiden', 'Daniel')), ('2026-12-25', STAFF_PEN_NAMES)]:
            original = dict(published_at=day + 'T12:00:00+00:00', title='Preview')
            revised = dict(original, title='Updated preview')
            name = worker_article('card', 'preview', json.dumps(original))['staff_pen_name']
            self.assertIn(name, names)
            self.assertEqual(worker_article('card', 'preview', json.dumps(revised))['staff_pen_name'], name)

    def test_public_boxing_sheet_requires_sanction_and_uses_only_confirmed_pairs(self):
        url = 'https://www.matchmyboxer.com/bout_sheet/5158'
        results = ('<h3>Event Details</h3><table><tr><th>Date</th><th>Name</th><th>Type</th>'
                   '<th>Address</th><th>Contact</th></tr><tr><td>2027-01-16 18:00:00</td>'
                   '<td>New Year Showdown</td><td>Sanctioned 932474</td><td>Belleville NJ, 07109</td>'
                   '<td>Contact information</td></tr></table>'
                   '<h3>Confirmed Matchups</h3><table><tr><th>Name</th><th>vs.</th><th>Name</th></tr>'
                   '<tr><td>First Boxer</td><td></td><td>Second Boxer</td></tr>'
                   '<tr><td>Third Boxer</td><td></td><td>To be announced</td></tr></table>'
                   '<h3>Pending Matchups</h3><table><tr><th>Name</th><th>vs.</th><th>Name</th></tr>'
                   '<tr><td>Pending Boxer</td><td></td><td>Yet Another Boxer</td></tr></table>')
        card = dict(self.card, name='New Year Showdown', state='nj', category='boxing', date='2027-01-16',
                    listing_only=True, lineup_sources=[('Match My Boxer confirmed bout sheet', url)])
        with patch('nationwide.fetch_source', return_value=(url, results)), \
                patch('nationwide.fetch_html', return_value=''):
            self.assertEqual(public_lineup('boxing-932474', card), [('First Boxer', 'Second Boxer', 'Amateur boxing')])
            self.assertIsNone(public_lineup('boxing-932475', card))
            self.assertIsNone(public_lineup('boxing-932474', dict(card, date='2027-01-17')))
        self.assertEqual(read_sheet(results.replace('Sanctioned 932474', 'Sparring 0')), (None, []))

    def test_tkotix_matches_alternate_ticket_and_commission_titles(self):
        self.assertTrue(matching_tkotix_title('Chaos in the Coop I', 'Chaos in the Coop - Chicken Ranch Casino Resort'))
        self.assertTrue(matching_tkotix_title('Foundation Fight Series 4 - Unfinished Business',
                                             'Josh Baker - Foundation Fight Amateur Boxing, Kickboxing, & MMA'))
        self.assertFalse(matching_tkotix_title('Chaos in the Coop I', 'Foundation Fight Series 4'))

    def test_tkotix_verifies_details_and_ignores_existing_cards_and_date_conflicts(self):
        def lead(name, date, venue, slug):
            return (f'<div class="tko-card"><h3 class="tko-title"><a href="https://arena.org/events/{slug}">'
                    f'{name}</a></h3><p class="tko-date">{date}</p><div class="tko-loc"><h4>{venue}</h4>'
                    '<p>10 South St, Dover, DE</p></div></div>')
        calendar = '<p>No upcoming events.</p><div id="tko-grid-mma">' + ''.join((
            lead('Cage Night 2', 'JANUARY 2, 2027', 'First Arena', 'live'),
            lead('Cage Night 3', 'JANUARY 3, 2027', 'Second Arena', 'wrong-date'),
            lead('Cage Night 4', 'JANUARY 4, 2027', 'Third Arena', 'existing'),
            lead('Cage Night 5', 'JANUARY 5, 2027', 'Fourth Arena', 'boxing'),
            lead('Foundation Fight Series 4', 'JANUARY 6, 2027', 'Fourth Arena', 'alternate'),
        )) + '</div>'
        pages = {'https://tkotix.com/mma/': calendar,
                 'https://arena.org/events/live': '<main><h1>Cage Night 2: Open Season</h1>'
                    '<p>January 2, 2027 at First Arena, Dover, DE. Live MMA.</p></main>',
                 'https://arena.org/events/wrong-date': '<script type="application/ld+json">'
                    '{"@type":"Event","name":"Cage Night 3","startDate":"2027-01-09"}</script>'
                    '<main><h1>Cage Night 3</h1><p>Originally January 3, 2027 at Second Arena, Dover, DE. Live MMA.</p></main>',
                 'https://arena.org/events/boxing': '<main><h1>Cage Night 5</h1>'
                    '<p>January 5, 2027 at Fourth Arena, Dover, DE. Live boxing.</p></main>'}
        known = {'existing': ('mma', {'name': 'Cage Night 4: Regional', 'state': 'de', 'date': '2027-01-04'})}
        known['primary-foundation'] = ('mma', {'name': 'Josh Baker - Foundation Fight MMA', 'state': 'de',
                                                'date': '2027-01-06'})
        known['ticket-foundation'] = ('mma', {'name': 'Foundation Fight Series 4', 'state': 'de',
                                               'date': '2027-01-06', 'discovered_via': 'TKOTIX'})
        with patch('nationwide.fetch_source', side_effect=lambda url, _: (url, pages[url])):
            card, = verified_tkotix_cards(known, '2026-12-10', '2027-02-08')
        self.assertEqual((card['name'], card['date'], card['state'], card['url']),
                         ('Cage Night 2: Open Season', '2027-01-02', 'de', 'https://arena.org/events/live'))
        self.assertNotIn('organizer_email', card)

    def test_minnesota_reads_table_year_and_ignores_weigh_ins(self):
        state, label, url, columns, fmt = COMMISSION_TABLES[2]
        html = '''<h2>January 2027</h2><table><tr><th>Date</th><th>Name</th><th>Time</th><th>Location</th></tr>
            <tr><td>Jan. 14</td><td>MMA Weigh-ins: LFA 249</td><td>Noon</td><td>Casino</td></tr>
            <tr><td>Jan. 15</td><td>MMA Event: LFA 249</td><td>4 p.m.</td><td>Casino</td></tr></table>'''
        card, = commission_cards(state, label, url, columns, fmt, html)
        self.assertEqual((card['name'], card['date']), ('LFA 249', '2027-01-15'))
        earlier = dict(card, name='LFA 249 – Prior Lake')
        self.assertEqual(matching_mma_card(card, {'original': ('mma', earlier)})[0], 'original')

    def test_detail_index_and_structured_mma_reader_verify_host_sport_and_location(self):
        index = 'https://example.org/events'
        html = '''<a href="/events/coga-95">Card</a><a href="/events/coga-95?format=ical">Calendar</a>
            <a href="https://outside.test/events/coga-96">Unrelated</a>'''
        url, = event_detail_urls(index, r'/events/coga-[\w-]+', html)
        self.assertEqual(url, index + '/coga-95')
        html = '''<script type="application/ld+json">{"@type":"SportsEvent","name":"COGA 95",
            "startDate":"2026-12-19T18:00:00-08:00","location":{"name":"Casino",
            "address":"Suquamish, Washington, 98392\\nUnited States"}}</script>'''
        with patch('nationwide.fetch_html', return_value=html):
            card, = promoter_cards('wa', 'Combat Games', url, mma_names=r'COGA\s+\d+\b')
            self.assertEqual(card['state'], 'wa')
            self.assertEqual(list(promoter_cards('or', 'Combat Games', url, mma_names=r'COGA\s+\d+\b')), [])

    def test_dot_sources_import_dated_events_and_filter_non_mma_bouts(self):
        rdc = '''<div class="rich-text__blocks"><div class="rich-text__text">
            RDC 29 December 12, 2026 1420 S 48th St. Springdale, AR Northwest Arkansas Convention Center
            </div><a href="https://www.eventbrite.com/e/rdc-29-tickets-123">Tickets</a></div>'''
        arkansas, = rdc_cards(rdc)
        self.assertEqual((arkansas['state'], arkansas['date']), ('ar', '2026-12-12'))
        self.assertEqual(arkansas['ticket_url'], 'https://www.eventbrite.com/e/rdc-29-tickets-123')

        def fight(style):
            return f'''<div class="fc-fight"><div class="fc-row">
                <div class="fc-fighter"><div class="fc-name"><a>First Fighter</a></div></div>
                <span>{style}</span><span>155 lbs</span>
                <div class="fc-fighter"><div class="fc-name"><a>Second Fighter</a></div></div>
                </div></div>'''

        detail = '''<h1>Clash at the Coosa 5</h1><table>
            <tr><td>Date</td><td>January 30, 2027</td></tr><tr><td>Venue</td><td>Coosa Landing</td></tr>
            <tr><td>Location</td><td>Gadsden, Alabama 35903</td></tr></table>'''
        detail += f'<section class="ft-fightcard">{fight("MMA")}{fight("Kickboxing")}</section>'
        link = '<a href="/event/Clash-at-the-Coosa-5-2779">Tickets</a>'
        pages = [f'<table><tr><td>{link}{link}</td></tr></table>', detail]
        cards = list(fightertix_cards(lambda _: pages.pop(0)))
        self.assertEqual([(card['state'], card['slug']) for card in cards], [('al', 'fightertix-2779')])
        self.assertEqual(fightertix_lineup(detail), [('First Fighter', 'Second Fighter', 'MMA · 155 lbs')])

        state, label, url, columns, fmt = COMMISSION_TABLES[0]
        header = ''.join(f'<th>{cell}</th>' for cell in columns)
        table = f'''<table><tr>{header}</tr>
            <tr><td>2027-01-20</td><td>Local Promoter</td><td>Gary</td><td>Casino</td><td>Pro/Amateur MMA</td></tr>
            <tr><td>2027-01-21</td><td>Boxing Promoter</td><td>Gary</td><td>Casino</td><td>Boxing</td></tr></table>'''
        event, = commission_cards(state, label, url, columns, fmt, table)
        self.assertEqual((event['state'], event['date']), ('in', '2027-01-20'))

    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.store = NationwideStore(Path(root) / 'regional.db', sqlite=True)
        self.store.initialize()
        self.now = datetime(2026, 12, 9, 18, tzinfo=timezone.utc)
        self.stamp = int(self.now.timestamp())
        self.slug = 'tx-test-card'
        self.card = dict(slug=self.slug, state='tx', category='mma', name='Regional Test',
                         date='2026-12-11', end_date='2026-12-11', venue='Test Arena',
                         url='https://example.org/card', source='Official card')

    def test_flagged_preview_preserves_verified_lineup_and_can_recover(self):
        save_scan(self.store, 'test', {self.slug: self.card}, self.stamp)
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', 'MMA')]), \
                patch('nationwide.editorial_request', return_value={'lead': 0}), \
                patch('nationwide.research_briefs', return_value=[]):
            with patch('nationwide.article_for', return_value=dict(title='More than just a fight', body='Details')):
                process_one(self.store, now=self.stamp)
            self.assertFalse(self.store.articles())
            self.assertEqual(self.store.lineup(self.slug)[0]['red'], 'Alice Red')
            process_one(self.store, now=self.stamp + DAY)
            article = self.store.articles()[self.slug]['regional-card-preview']
            self.assertIn('Alice Red and Bob Blue meet', article['summary'])
            self.assertNotIn('One matchup to watch', article['body'])

    def test_all_states_are_polled_and_failed_source_retains_card(self):
        save_scan(self.store, 'tx-usab', {self.slug: self.card}, self.stamp)
        with patch('nationwide.fetch_state_boxing', return_value=[]) as fetch, \
                patch('nationwide.REGIONAL_SOURCES', {}), patch('nationwide.camo_cards', return_value=[]), \
                patch('nationwide.fetch_source', side_effect=lambda url, _: (url, '<p>No upcoming events</p>')), \
                patch('nationwide.editorial_request', return_value=None), \
                patch('nationwide.curated_cards', return_value=[]), \
                patch('nationwide.fetch_html', return_value='<p>No events found</p>'):
            scan(self.store, today=self.now.date())
        self.assertEqual(len(STATES), 50)
        self.assertEqual({call.args[0] for call in fetch.call_args_list}, set(STATES))
        save_scan(self.store, 'tx-usab', None, self.stamp + 10)
        self.assertEqual(self.store.card(self.slug), ('mma', self.card))

    def test_gap_readers_cover_all_25_states_and_use_local_commission_date(self):
        coverage = {source[0] for source in (*GAP_STRUCTURED_SOURCES, *HTML_SCHEDULE_SOURCES,
                                             *EMPTY_SCHEDULE_SOURCES)}
        self.assertEqual(coverage, set('ak ct de hi il ks ky la me md ma mi nh nm nc nd ok ri sc sd tn vt va wv wy'.split()))
        html = '''<div class="views-row"><div class="views-field-title"><a href="/events/card">
            Main Stage MMA - Bluefield, WV</a></div><div class="views-field-field-start-date">
            <time datetime="2027-01-10T00:00:00Z">Saturday, January 9, 2027 - 7:00 pm</time></div></div>'''
        state, label, url, reader = HTML_SCHEDULE_SOURCES[-1]
        card, = html_schedule_cards(state, label, url, reader, html)
        self.assertEqual((card['state'], card['date'], card['venue']), ('wv', '2027-01-09', 'Bluefield, WV'))

    def test_visit_detroit_reader_uses_visible_venue_and_rescheduled_date(self):
        url = 'https://visitdetroit.com/events/motorcity-cage-night-xxvii/'
        html = '''<script type="application/ld+json">{"@type":"Event","name":"MotorCity Cage Night XXVII",
          "description":"Live mixed martial arts","startDate":"2026-12-30T19:00:00-05:00",
          "location":{"name":"MotorCity Cage Night XXVII","address":"MotorCity Cage Night XXVII"}}</script>
          <div class="detail__address"><span class="is-location">Sound Board at MotorCity Casino Hotel</span>
          <span>2901 Grand River Avenue</span><span>Detroit, Michigan 48201</span></div>'''
        card, = promoter_cards('mi', 'Visit Detroit', url, mma_names='', html=html)
        self.assertEqual((card['date'], card['venue']), ('2026-12-30', 'Sound Board at MotorCity Casino Hotel'))
        self.assertTrue(card['listing_only'])

    def test_gap_lineup_excludes_unrelated_scores_and_hides_old_rows(self):
        card = dict(self.card, state='mi', venue='Test Arena')
        html = '''<main><h1>Regional Test</h1><p>December 11, 2026 at Test Arena, Detroit, MI</p>
            <section><p>Upcoming MMA event</p><p>Detroit Red Wings vs. New York Rangers</p></section></main>'''
        with patch('nationwide.fetch_html', return_value=html), patch('nationwide.editorial_request') as ai:
            self.assertIsNone(public_lineup(self.slug, card, store=self.store))
            ai.assert_not_called()
        save_scan(self.store, 'fixture', {self.slug: card}, self.stamp)
        with self.store.transaction(write=True) as db:
            fingerprint, = db('SELECT fingerprint FROM nationwide_cards WHERE slug=?', (self.slug,)).fetchone()
            db('INSERT INTO nationwide_lineups VALUES (?,?,?,?)',
               (self.slug, fingerprint, json.dumps([{'red': 'Detroit Red Wings', 'blue': 'New York Rangers'}]), self.stamp))
        self.assertEqual(self.store.lineup(self.slug), [])
        self.assertEqual(self.store.lineups()[self.slug], [])

    def test_vermont_reads_mma_pairs_from_both_mixed_card_formats(self):
        card = dict(self.card, name='Bare Intentions — DonnyBrooke Fight Promotions', state='vt',
                    venue='DoubleTree by Hilton Burlington Vermont', date='2027-01-23',
                    url='https://www.joincombatconnect.com/event/bare-intentions')
        direct = '''<h1 class="wp-block-post-title">Bare Intentions</h1><div class="entry-content">
            <span class="tc_event_date_title_front">January 23, 2027</span>
            <span class="tc_event_location_title_front">DoubleTree by Hilton, South Burlington, VT</span>
            <p>185 MMA Brooklyn Gardley VS David Ebigghausen</p><p>125 MMA Rajai Abdo VS Connor Shantyrohe</p>
            <p>135 MMA First Fighter VS TBA</p><p>230 Muay Thai Marc Fil-aime VS Christian Bayles</p></div>'''
        listing = f'''<h1>{card['name']}</h1><div>January 23, 2027 at {card['venue']}, South Burlington, VT
            FEATURED MATCHUPS • Brooklyn Gardley vs. David Ebigghausen — 185 lb MMA
            • Rajai Abdo vs. Connor Shantyrohe — 125 lb MMA • Marc Fil-aime vs. Christian Bayles — 230 lb Muay Thai
            </div>'''
        expected = [('Brooklyn Gardley', 'David Ebigghausen', 'MMA · 185 lb'),
                    ('Rajai Abdo', 'Connor Shantyrohe', 'MMA · 125 lb')]
        with patch('nationwide.fetch_source', side_effect=[('', direct), TimeoutError(), ('', listing),
                                                          ('', direct.replace('January 23', 'January 24'))]):
            self.assertEqual(public_lineup(BARE_INTENTIONS, card), expected)
            self.assertEqual(public_lineup(BARE_INTENTIONS, card), expected)
            with self.assertRaises(ValueError):
                public_lineup(BARE_INTENTIONS, card)

    def test_nfc_guide_allows_one_preview_after_brief_window(self):
        card = dict(self.card, name='NFC 195', state='ga', slug=NFC_195, date='2027-01-22', end_date='2027-01-22',
                    venue='Live! at the Battery Atlanta, Atlanta, GA')
        poster = '35800398-b887-4f64-a02c-2bdf641eb4b1/NFC195_Leach_Scalise.jpg'
        image = f'<img data-src="https://images.squarespace-cdn.com/content/v1/id/{poster}">'
        html = f'''<div class="nfc195-date"><time datetime="2027-01-22"></time></div>
            <h1 id="nfc195-title">NFC #195</h1><p class="nfc195-venue-title">Live! at The Battery Atlanta</p>
            <p class="nfc195-match">Elizabeth Gonzalez vs. Amanda Wellmaker</p>
            <p>NFC MMA Flyweight Championship</p>{image}{image}
            <img data-src="https://images.squarespace-cdn.com/another/Unknown.jpeg">'''
        now = self.stamp + 15 * DAY
        save_scan(self.store, 'fixture', {NFC_195: card, self.slug: self.card}, now)
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_cards SET status='waiting-lineup',next_check=?", (now + DAY,))
        self.assertEqual(wake_promoter_cards(self.store, now, datetime.fromtimestamp(now, PACIFIC).date()), 1)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.fetch_source', return_value=('', html)) as fetch:
            self.assertTrue(process_one(self.store, now=now))
            self.assertEqual(len(self.store.lineup(NFC_195)), 2)
            self.assertFalse(self.store.articles(NFC_195))
            self.assertTrue(process_one(self.store, now=now + DAY))
            preview = self.store.articles(NFC_195)[NFC_195]['regional-card-preview']
            self.assertIn('Kris Leach', preview['body'])
            self.assertIn('Amanda Wellmaker', preview['title'])
            fetch.return_value = '', html.replace(image, '')
            self.assertTrue(process_one(self.store, now=now + 2 * DAY))
            updated = self.store.articles(NFC_195)[NFC_195]
            self.assertEqual(list(updated), ['regional-card-preview'])
            self.assertNotIn('Kris Leach', updated['regional-card-preview']['body'])
            self.assertEqual(preview['published_at'], updated['regional-card-preview']['published_at'])

    def test_combat_zone_keeps_specialty_bouts_out_of_mma_preview(self):
        card = dict(self.card, name='Combat Zone 95', state='nh', slug=COMBAT_ZONE_95,
                    venue='SNHU Arena', date='2027-02-20', end_date='2027-02-20')
        html = '<script type="module" src="/assets/index-aBc_1.js"></script>'
        data = '''e="Combat Zone 95",d="2027-02-20T17:00:00-05:00",v="SNHU Arena",l={state:"NH"},
            cards=[{image:"/images/cz-95/Rosa-Pilla.webp",fighters:"Rosa vs Pilla"},
            {image:"/images/cz-95/Chiasson-Oracio.webp",fighters:"Chiasson vs Oracio Jr"},
            {image:"/images/cz-95/Shawdee-Thomas.webp",fighters:"Shawdee vs Thomas"},
            {image:"/images/cz-95/Teer-Bilodeau.webp",fighters:"Teer vs Replacement"},
            {image:"/images/cz-94/Shakir-Howard.webp",fighters:"Shakir vs Howard"}]'''
        now = int(datetime(2027, 1, 9, 11, tzinfo=PACIFIC).timestamp())
        save_scan(self.store, 'fixture', {COMBAT_ZONE_95: card}, now)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.fetch_source', side_effect=[('', html), ('', data)] * 3):
            process_one(self.store, now=now)
            self.assertEqual(len(self.store.lineup(COMBAT_ZONE_95)), 3)
            process_one(self.store, now=now + DAY)
            self.assertFalse(self.store.articles(COMBAT_ZONE_95))
            window = int(datetime(2027, 1, 11, tzinfo=PACIFIC).timestamp())
            self.assertTrue(process_one(self.store, now=window))
            preview = self.store.articles(COMBAT_ZONE_95)[COMBAT_ZONE_95]['regional-card-preview']
            self.assertIn('Rosa vs. Pilla', preview['body'])
            self.assertNotIn('Chiasson', preview['body'])
            self.assertNotIn('Shawdee', preview['body'])

    def test_discovery_follows_search_candidates_and_reopens_saved_sources(self):
        source = 'https://www.eventbrite.com/e/verified-mma-card'
        html = '''<table><tr><th>Event</th><th>Date</th><th>Venue</th><th>State</th><th>Sport</th></tr>
            <tr><td>Island Fight Night</td><td>2027-01-23</td><td>Island Arena</td><td>HI</td><td>MMA</td></tr>
            <tr><td>Expired MMA</td><td>2026-01-23</td><td>Island Arena</td><td>HI</td><td>MMA</td></tr>
            <tr><td>Wrong state MMA</td><td>2027-01-23</td><td>Island Arena</td><td>CA</td><td>MMA</td></tr>
            <tr><td>Boxing Night</td><td>2027-01-24</td><td>Island Arena</td><td>HI</td><td>Boxing</td></tr></table>'''
        def read(url, _):
            return url, html if url == source else '<h1>Promoter</h1>'
        with patch('nationwide.STATES', {'hi': 'Hawaii'}), patch('nationwide.fetch_source', side_effect=read), \
                patch('nationwide.editorial_request', return_value={'urls': ['https://other.test/e/candidate', source]}) as ai:
            discover_gaps(self.store, self.now.date(), '2027-02-07', self.stamp, {})
            with self.store.transaction() as db:
                self.assertEqual(db('SELECT state FROM nationwide_discovery_queue').fetchall(), [('hi',)])
            for offset in (0, DAY):
                discover_gaps(self.store, self.now.date(), '2027-02-07', self.stamp + offset, {}, search_state='hi')
            ai.assert_called_once()
        (_, card), = self.store.cards().values()
        self.assertEqual((card['name'], card['date'], card['url']), ('Island Fight Night', '2027-01-23', source))
        self.assertEqual(self.store.research('mma-source-search-v2:hi')[1]['urls'], [source])

    def test_open_web_candidates_require_two_source_owners_and_verify_bouts(self):
        primary = 'https://newpromoter.com/cards/island'
        secondary = 'https://islandvenue.org/events/island'
        same_owner = 'https://tickets.newpromoter.com/island'
        event = {'name': 'Island Fight Night', 'date': '2027-01-23', 'venue': 'Island Arena',
                 'sources': [primary, same_owner]}
        html = '''<main><h1>Island Fight Night</h1><p>January 23, 2027 · Island Arena, Honolulu, HI</p>
            <p>MMA: First Fighter vs. Second Fighter</p><p>Boxing: Third Fighter vs. Fourth Fighter</p>
            <p>MMA: Fifth Fighter defeated Sixth Fighter</p></main>'''
        with patch('nationwide.fetch_source', side_effect=lambda url, _: (url, html)):
            self.assertIsNone(searched_card('hi', event, ()))
            self.assertIsNone(searched_card('ca', {**event, 'sources': [primary, secondary]}, ()))
            card = searched_card('hi', {**event, 'sources': [primary, secondary]}, ())
            self.assertEqual(card['url'], primary)
            bouts = [{'red': 'First Fighter', 'blue': 'Second Fighter', 'url': secondary},
                     {'red': 'Third Fighter', 'blue': 'Fourth Fighter', 'url': secondary},
                     {'red': 'Fifth Fighter', 'blue': 'Sixth Fighter', 'url': secondary}]
            with patch('nationwide.editorial_request', return_value={'bouts': bouts}) as request:
                for offset in (0, DAY):
                    self.assertEqual(search_lineup(self.store, card['slug'], card, [], self.stamp + offset),
                                     [('First Fighter', 'Second Fighter', 'MMA')])
                request.assert_called_once()

    def test_missing_bout_search_updates_gap_card_before_article_window(self):
        day = (self.now.date() + timedelta(days=55)).isoformat()
        card = dict(self.card, state='hi', date=day, end_date=day)
        save_scan(self.store, 'fixture', {self.slug: card}, self.stamp)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1'}), \
                patch('nationwide.public_lineup', return_value=None), \
                patch('nationwide.search_lineup', return_value=[('First Fighter', 'Second Fighter', 'MMA')]) as search, \
                patch('nationwide.editorial_request') as editorial:
            self.assertTrue(process_one(self.store, now=self.stamp))
            search.assert_called_once()
            editorial.assert_not_called()
        self.assertEqual(self.store.lineups()[self.slug][0]['red'], 'First Fighter')
        self.assertEqual(self.store.articles(self.slug), {})

    def test_activating_publishing_only_wakes_eligible_ready_cards(self):
        today = self.now.astimezone(PACIFIC).date()
        for name, days, status in (('ready', 40, 'ready'), ('too-early', 41, 'ready'),
                                   ('staggered', 30, 'waiting-briefs'), ('past', -1, 'ready')):
            day = (today + timedelta(days=days)).isoformat()
            save_scan(self.store, name, {name: dict(self.card, date=day, end_date=day)}, self.stamp)
            with self.store.transaction(write=True) as db:
                db('UPDATE nationwide_cards SET status=?,next_check=? WHERE slug=?',
                   (status, self.stamp + DAY, name))
        self.assertEqual(wake_ready_articles(self.store, self.stamp, today), 1)
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT slug FROM nationwide_cards WHERE next_check=?',
                                (self.stamp,)).fetchall(), [('ready',)])

    def test_fallback_reads_calendar_and_rejects_outside_or_private_sources(self):
        url = 'https://example.org/events.ics'
        html = ('BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:MMA Night\r\nDTSTART;VALUE=DATE:20270123\r\n'
                'LOCATION:Example Arena\\, Honolulu\\, HI\r\nEND:VEVENT\r\nEND:VCALENDAR')
        card, = fallback_cards('hi', 'Example arena', url, html, ('example.org',))
        self.assertEqual(card['date'], '2027-01-23')
        self.assertTrue(card['listing_only'])
        self.assertFalse(allowed_url('https://example.org.other.test/events', ('example.org',)))
        with patch('mma_discovery.socket.getaddrinfo', return_value=[(0, 0, 0, '', ('127.0.0.1', 443))]):
            with self.assertRaisesRegex(ValueError, 'non-public-address'):
                fetch_source(url, ('example.org',))

    def test_verified_lineup_appears_at_60_days_and_articles_wait_for_day_40(self):
        day = (self.now.date() + timedelta(days=60)).isoformat()
        save_scan(self.store, 'test', {self.slug: dict(self.card, date=day, end_date=day)}, self.stamp)
        evidence = [('Alice Red', 'Bob Blue', 'MMA')]
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.public_lineup', return_value=evidence), \
                patch('nationwide.editorial_request', return_value={'lead': 0}) as editor:
            self.assertTrue(process_one(self.store, now=self.stamp))
            self.assertEqual(self.store.lineup(self.slug)[0]['red'], 'Alice Red')
            self.assertFalse(self.store.articles(self.slug))
            self.assertTrue(process_one(self.store, now=self.stamp + 19 * DAY))
            self.assertFalse(self.store.articles(self.slug))
            editor.assert_not_called()
            self.assertTrue(process_one(self.store, now=self.stamp + 20 * DAY))
            self.assertIn('regional-card-preview', self.store.articles(self.slug)[self.slug])

    def test_registry_duplicate_groups_same_event_and_rejects_external_links(self):
        html = """<table><tr><td>12/11/2026</td><td>MMA</td><td>
            <a href="https://outside.example/events/example:570c64b8-7fe2-4407-bda8-ff047747e001">Other</a>
            <a href="/events/example:570c64b8-7fe2-4407-bda8-ff047747e001">Regional Test</a>
            </td></tr></table>"""
        entries = registry_links(html, self.now.date())
        self.assertEqual(len(entries), 1)
        card = {key: value for key, value in self.card.items() if key != 'slug'}
        card['url'] = next(iter(entries.values()))[0]
        self.assertEqual(existing_slug(card, {self.slug: ('mma', self.card)}), self.slug)

    def test_location_only_registry_uses_official_alternate_and_survives_its_outage(self):
        registry = 'https://combatreg.com/events/example:570c64b8-7fe2-4407-bda8-ff047747e001'
        card = dict(self.card, url=registry, lineup_sources=[('Promoter', self.card['url'])])
        location = '<table><tr><th>Location:</th><td>Test Arena, Texas United States</td></tr></table>'
        poster = ('<h1>Regional Test</h1><p>December 11, 2026 at Test Arena, Austin, TX</p>'
                  '<p>MMA Alice Red vs. Bob Blue</p>')
        save_scan(self.store, 'registry', {self.slug: card}, self.stamp)
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.fetch_html', side_effect=[location, poster, location, TimeoutError()]), \
                patch('nationwide.editorial_request', return_value={
                    'bouts': [{'red': 'Alice Red', 'blue': 'Bob Blue', 'row': 0}]}) as editor:
            self.assertTrue(process_one(self.store, now=self.stamp))
            lineup = self.store.lineup(self.slug)
            self.assertEqual(lineup[0]['blue'], 'Bob Blue')
            articles = self.store.articles(self.slug)
            self.assertIn('Alice Red vs. Bob Blue', articles[self.slug]['regional-card-preview']['body'])
            editor.return_value = None
            self.assertTrue(process_one(self.store, now=self.stamp + DAY))
            self.assertEqual(self.store.lineup(self.slug), lineup)
            self.assertEqual(self.store.articles(self.slug), articles)

    def test_registry_fallback_checks_the_camo_event_and_date(self):
        registry = 'https://combatreg.com/events/example:570c64b8-7fe2-4407-bda8-ff047747e001'
        camo = 'https://camomma.org/events/regional-test'
        card = dict(self.card, state='ca', url=registry, lineup_sources=[('CAMO', camo)])
        page = (f'<link rel="canonical" href="{camo}"><div><span data-slot="badge">amateur</span>'
                '<h1>Regional Test</h1></div><p>When</p><p>Friday, December 11, 2026</p>'
                '<h2>Bout Card</h2><div data-slot="card"><p>Bout 3</p>'
                '<p title="Red Corner">Alice Red</p><p title="Blue Corner">Bob Blue</p></div>')
        with patch('nationwide.fetch_html', return_value='<p>Location:</p>'), \
                patch('amateur_events.fetch_html', return_value=page):
            self.assertEqual(public_lineup(self.slug, card), [('Alice Red', 'Bob Blue', '')])
            self.assertIsNone(public_lineup(self.slug, dict(card, date='2026-12-12')))
            self.assertIsNone(public_lineup(self.slug, dict(card, name='Another Event')))

    def test_registry_fallback_rejects_a_different_registry_event(self):
        registry = 'https://combatreg.com/events/example:570c64b8-7fe2-4407-bda8-ff047747e001'
        card = dict(self.card, url=registry, lineup_sources=[('Registry', registry[:-1] + '2')])
        with patch('nationwide.fetch_html', return_value='<p>Location:</p>') as fetch:
            self.assertIsNone(public_lineup(self.slug, card))
            fetch.assert_called_once_with(registry)

    def test_reordering_and_detail_edits_do_not_restart_the_brief_window(self):
        card = dict(self.card, date='2027-01-02', end_date='2027-01-02')
        save_scan(self.store, 'test', {self.slug: card}, self.stamp)
        original = [('Alice Red', 'Bob Blue', ''), ('Jade West', 'Sam East', '')]
        revised = [('Sam East', 'Jade West', '125 lb'), ('Bob Blue', 'Alice Red', '3 rounds')]
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.public_lineup', side_effect=[original, revised]):
            self.assertTrue(process_one(self.store, now=self.stamp))
            self.assertFalse(self.store.articles(self.slug))
            self.assertTrue(process_one(self.store, now=self.stamp + 2 * DAY))
            article = self.store.articles(self.slug)[self.slug]['regional-card-preview']
            self.assertIn('Sam East vs. Jade West', article['body'])
            self.assertEqual(self.store.lineup(self.slug)[0]['details'], '125 lb')

    def test_replacing_an_opponent_starts_a_new_brief_window(self):
        card = dict(self.card, date='2027-01-02', end_date='2027-01-02')
        save_scan(self.store, 'test', {self.slug: card}, self.stamp)
        original = [('Alice Red', 'Bob Blue', '')]
        revised = [('Alice Red', 'Casey Blue', '')]
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.public_lineup', side_effect=[original, revised, revised]):
            self.assertTrue(process_one(self.store, now=self.stamp))
            self.assertTrue(process_one(self.store, now=self.stamp + 2 * DAY))
            self.assertFalse(self.store.articles(self.slug))
            self.assertTrue(process_one(self.store, now=self.stamp + 4 * DAY))
            article = self.store.articles(self.slug)[self.slug]['regional-card-preview']
            self.assertIn('Alice Red vs. Casey Blue', article['body'])

    def test_evolving_boxing_card_keeps_its_deadline_but_publishes_only_current_pairs(self):
        slug = 'boxing-786233'
        card = dict(self.card, slug=slug, state='nj', category='boxing',
                    date='2027-01-02', end_date='2027-01-02')
        save_scan(self.store, 'test', {slug: card}, self.stamp)
        original = [('Alice Red', 'Bob Blue', ''), ('Jade West', 'Sam East', '')]
        revised = [('Jade West', 'Sam East', ''), ('Alice Red', 'Casey Blue', ''),
                   ('Jesse North', 'Charlie South', '')]
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.public_lineup', side_effect=[original, revised]):
            self.assertTrue(process_one(self.store, now=self.stamp))
            self.assertFalse(self.store.articles(slug))
            self.assertTrue(process_one(self.store, now=self.stamp + 2 * DAY))
            article = self.store.articles(slug)[slug]['regional-card-preview']
            self.assertNotIn('Bob Blue', article['body'])
            for red, blue, _ in revised:
                self.assertIn(f'{red} vs. {blue}', article['body'])

    def test_changed_matchup_updates_same_article_and_cancellation_corrects_it(self):
        save_scan(self.store, 'test', {self.slug: self.card}, self.stamp)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', 'MMA')]) as lineup:
            self.assertTrue(process_one(self.store, now=self.stamp))
            first = self.store.articles(self.slug)[self.slug]['regional-card-preview']
            self.assertFalse(process_one(self.store, now=self.stamp))
            lineup.return_value = [('Alice Red', 'Casey Blue', 'MMA')]
            self.assertTrue(process_one(self.store, now=self.stamp + DAY))
            changed = self.store.articles(self.slug)[self.slug]['regional-card-preview']
            self.assertIn('Casey Blue', changed['body'])
            self.assertNotIn('Bob Blue', changed['body'])
            self.assertEqual(changed['published_at'], first['published_at'])
            save_scan(self.store, 'test', {self.slug: dict(self.card, calendar_visible=False)}, self.stamp + DAY + 1)
            self.assertTrue(process_one(self.store, now=self.stamp + DAY + 1))
            self.assertIn('cancelled', self.store.articles(self.slug)[self.slug]['regional-card-preview']['body'])

    def test_cancellation_survives_lower_authority_scan_until_source_reinstates(self):
        save_scan(self.store, 'promoter', {self.slug: self.card}, self.stamp)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', '')]):
            process_one(self.store, now=self.stamp)
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, calendar_visible=False)}, self.stamp + 1)
        save_scan(self.store, 'existing-cards', {self.slug: self.card}, self.stamp + 2)
        save_scan(self.store, 'registry', {self.slug: dict(self.card, calendar_visible=True)}, self.stamp + 3)
        self.assertFalse(self.store.card(self.slug)[1]['calendar_visible'])
        self.assertIn('cancelled', self.store.articles(self.slug)[self.slug]['regional-card-preview']['body'])
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, calendar_visible=True)}, self.stamp + 4)
        self.assertTrue(self.store.card(self.slug)[1]['calendar_visible'])

    def test_camo_rechecks_inside_editorial_window_and_preserves_last_good_revision(self):
        slug = 'mma-local'
        card = dict(self.card, slug=slug, state='ca', url='https://camomma.org/events/local',
                    date='2027-01-17', end_date='2027-01-17')
        save_scan(self.store, 'camo', {slug: card}, self.stamp)
        page = ('<h1>Regional Test</h1><h2>Bout Card</h2><div data-slot="card"><p>Bout 1</p>'
                '<p title="Red Corner">Alice Red</p><p title="Blue Corner">Bob Blue</p></div>')
        moved = '<p>When</p><p>Monday, January 18, 2027</p>' + page.replace('Bob Blue', 'Other Fighter')
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='0'), \
                patch('amateur_events.fetch_html', side_effect=[page, '<h1>Regional Test</h1>', moved,
                                                               page.replace('Bob Blue', 'New Fighter')]):
            self.assertTrue(process_one(self.store, now=self.stamp))
            save_scan(self.store, 'existing-cards', {slug: dict(card, venue='Seed venue')}, self.stamp + 1)
            for hour in (4, 5):
                self.assertTrue(process_one(self.store, now=self.stamp + hour * 3600))
                self.assertEqual(self.store.lineup(slug)[0]['blue'], 'Bob Blue')
            self.assertTrue(process_one(self.store, now=self.stamp + 6 * 3600))
            self.assertEqual(self.store.lineup(slug)[0]['blue'], 'New Fighter')

    def test_empty_confirmed_lineup_withdraws_bouts_but_an_outage_preserves_them(self):
        card = dict(self.card, url='https://camomma.org/events/test')
        save_scan(self.store, 'test', {self.slug: card}, self.stamp)
        evidence = [dict(red='Alice Red', blue='Bob Blue')]
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.fetch_camo_lineup', side_effect=[(self.slug, lineup, None)
                      for lineup in (evidence, None, [])]):
            process_one(self.store, now=self.stamp)
            with self.store.transaction(write=True) as db:
                db('''INSERT INTO nationwide_features(event_slug,story_slug,story,pairing) VALUES (?,?,?,?)''',
                   (self.slug, 'fighter-profile', '{}', '["Alice Red", "Bob Blue"]'))
            process_one(self.store, now=self.stamp + DAY // 4 + DAY)
            self.assertEqual(self.store.lineup(self.slug)[0]['red'], 'Alice Red')
            self.assertIn('fighter-profile', self.store.articles(self.slug)[self.slug])
            process_one(self.store, now=self.stamp + DAY + DAY // 2)
            self.assertEqual(self.store.lineup(self.slug), [])
            articles = self.store.articles(self.slug)[self.slug]
            self.assertNotIn('fighter-profile', articles)
            article = articles['regional-card-preview']
            self.assertNotIn('Alice Red', article['body'])
            self.assertIn('lineup', article['body'])
            previous = self.store.research(f'camo-preview:{self.slug}:{self.stamp + DAY + DAY // 2}')
            self.assertIn('Alice Red vs. Bob Blue', previous[1]['body'])

    def test_outreach_drops_withdrawn_contact_and_will_not_claim_cancelled_card(self):
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, organizer_email='office@example.org')}, self.stamp)
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, organizer_email='')}, self.stamp + 1)
        self.assertFalse(self.store.outreach())
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, organizer_email='office@example.org')},
                  self.stamp + 2)
        save_scan(self.store, 'promoter', {self.slug: dict(self.card, calendar_visible=False)}, self.stamp + 3)
        self.assertFalse(self.store.outreach())
        self.assertIsNone(self.store.claim_outreach(self.slug, self.stamp + 4))

    def test_budget_refuses_paid_call_when_cap_is_reached(self):
        with patch.dict('os.environ', {'NATIONWIDE_API_BUDGET_USD': '1', 'OPENAI_API_KEY': 'test-key'}), \
                patch('nationwide.request_json', return_value={'ok': True}) as call:
            from datetime import datetime
            month = datetime.now(timezone.utc).strftime('%Y-%m')
            with self.store.transaction(write=True) as db:
                db('INSERT INTO nationwide_api_budget VALUES (?,?)', (month, 999999))
            self.assertIsNone(editorial_request(self.store, 'gpt-6.2-sol', 'test', {}, {}))
            call.assert_not_called()

    def test_outreach_is_claimed_once_and_contact_stays_private(self):
        save_scan(self.store, 'test', {self.slug: dict(self.card, organizer_email='office@example.org')}, self.stamp)
        self.assertNotIn('organizer_email', self.store.card(self.slug)[1])
        self.assertEqual(self.store.claim_outreach(self.slug, self.stamp)[0], 'office@example.org')
        self.assertIsNone(self.store.claim_outreach(self.slug, self.stamp))
        self.assertEqual(self.store.mark_sent(self.slug, self.stamp + 1), 1)
        self.assertEqual(self.store.mark_sent(self.slug, self.stamp + 2), 0)

    def test_outreach_history_preserves_send_and_reply_timestamps(self):
        save_scan(self.store, 'test', {self.slug: dict(self.card, organizer_email='office@example.org')}, self.stamp)
        self.assertEqual(self.store.outreach_history(), [])
        self.assertEqual(self.store.mark_replied(self.slug, self.stamp, 'Too early'), 0)
        self.store.claim_outreach(self.slug, self.stamp)
        self.assertEqual(self.store.outreach_history()[0][4:], (self.stamp, None, None, None))
        self.store.mark_sent(self.slug, self.stamp + 10)
        self.assertIsNone(self.store.pending_notice(self.slug))
        self.store.mark_replied(self.slug, self.stamp + 20, 'Lineup update received')
        self.store.mark_replied(self.slug, self.stamp + 30, 'Added note')
        self.assertEqual(self.store.outreach_history()[0][4:],
                         (self.stamp, self.stamp + 10, self.stamp + 20, 'Added note'))

    def test_outreach_history_page_requires_access_and_reopens_notice(self):
        app = Flask(__name__)
        app.secret_key = 'test-key'
        app.jinja_loader = ChoiceLoader([DictLoader({'base.html': '{% block content %}{% endblock %}'}),
                                          FileSystemLoader(Path(__file__).resolve().parents[1] / 'templates')])
        app.extensions['nationwide'] = self.store
        app.add_url_rule('/regional/events/<slug>', 'amateur_event_page', lambda slug: slug)
        register_brief_submission(app, {}, lambda: None, 'upload-test')
        date = (datetime.now(PACIFIC).date() + timedelta(days=1)).isoformat()
        save_scan(self.store, 'test', {self.slug: dict(self.card, date=date, end_date=date,
                                                      organizer_email='office@example.org')}, self.stamp)
        client = app.test_client()
        route = '/fighter-briefs/outreach'
        self.assertEqual(client.get(route).status_code, 403)
        with client.session_transaction() as session:
            session.update(brief_upload_scope=sha256(b'upload-test').hexdigest(), csrf='test')
        self.assertEqual(client.post(route, data={'action': 'claim', 'event': self.slug}).status_code, 400)
        for action in ('claim', 'sent', 'reply'):
            response = client.post(route, data={'action': action, 'event': self.slug, 'csrf': 'test',
                                                'note': 'Received a new fight card'})
            self.assertEqual(response.status_code, 200 if action == 'claim' else 303)
            if action == 'claim':
                self.assertIn(b'Reopen unsent notice', client.get(route).data)
                self.assertIn(b'office@example.org', client.get(route, query_string={'event': self.slug}).data)
        response = client.get(route)
        self.assertIn(b'Received a new fight card', response.data)
        self.assertIn('no-store', response.headers['Cache-Control'])

    def test_registry_lineup_ignores_past_events_and_recap_requires_explicit_result(self):
        url = 'https://combatreg.com/events/example:570c64b8-7fe2-4407-bda8-ff047747e001'
        card = dict(self.card, url=url)
        lineup = ('<div class="event--main-fight"><a href="/fighters/red">Alice Red</a>'
                  '<a href="/fighters/blue">Bob Blue</a><div class="col-sm-10">{result}</div></div>'
                  '<aside>Another Red vs. Someone Blue</aside>')
        save_scan(self.store, 'registry', {self.slug: card}, self.stamp)
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}), \
                patch('nationwide.fetch_html', return_value=lineup.format(
                    result='Fight is scheduled for 3 rounds. (Bantamweight Division)')) as fetch:
            self.assertEqual(public_lineup(self.slug, card), [('Alice Red', 'Bob Blue',
                             '3 scheduled rounds · Bantamweight Division')])
            process_one(self.store, now=self.stamp)
            process_one(self.store, now=self.stamp + 3 * DAY)
            self.assertNotIn('fight-results', self.store.articles(self.slug)[self.slug])
            fetch.return_value = lineup.format(result='Bob Blue defeated Alice Red by KO at 00:32 of Round 1')
            process_one(self.store, now=self.stamp + 4 * DAY)
            recap = self.store.articles(self.slug)[self.slug]['fight-results']
            self.assertEqual(recap['body'], 'Bob Blue defeated Alice Red by knockout in 32 seconds.')
            self.assertEqual(recap['result_lines'], ['Bob Blue defeated Alice Red by KO at 00:32 of Round 1'])
            self.assertNotIn('Someone Blue', recap['body'])

    def test_research_requires_source_text_and_reuses_verified_excerpts(self):
        bouts = [('Alice Red', 'Bob Blue', '')]
        excerpt = 'Alice Red won the regional tournament last year.'
        brief = {'fighter': 'Alice Red', 'excerpt': excerpt, 'url': self.card['url']}
        bogus = {'fighter': 'Bob Blue', 'excerpt': 'Bob Blue won a tournament in Texas.', 'url': 'https://other.test/'}
        with patch('nationwide.editorial_request', return_value={'briefs': [brief, bogus]}) as model, \
                patch('nationwide.fetch_html', return_value=f'<p>{excerpt}</p>') as fetch:
            initial = research_briefs(self.store, self.card, bouts, {}, self.stamp)
            cached = research_briefs(self.store, self.card, bouts, {}, self.stamp + DAY)
        self.assertEqual(len(initial), 1)
        self.assertEqual(initial[0][1:3], (excerpt, self.card['url']))
        self.assertEqual(cached[0][1:3], [excerpt, self.card['url']])
        model.assert_called_once()
        fetch.assert_called_once_with(self.card['url'])

    def test_new_state_event_and_published_story_are_public(self):
        now = datetime.now(PACIFIC)
        day = (now.date() + timedelta(days=2)).isoformat()
        slug = 'wy-test-card'
        card = dict(self.card, slug=slug, state='wy', date=day, end_date=day,
                    ticket_url='https://example.org/tickets')
        save_scan(self.store, 'fixture', {slug: card}, int(now.timestamp()))
        with patch.dict('os.environ', {'NATIONWIDE_ENABLED': '1', 'NATIONWIDE_AUTO_PUBLISH': '1',
                                     'OPENAI_API_KEY': ''}), \
                patch('app.NationwideStore', return_value=self.store), \
                patch('regional_spotlight.NationwideStore', return_value=self.store), \
                patch('app.register_event_discussions', side_effect=lambda app, _: register_event_discussions(app, '')), \
                patch('app.register_regional_polls', side_effect=lambda app, _: register_regional_polls(app, '')), \
                patch('app.register_fight_sheet', side_effect=lambda app, _: register_fight_sheet(app, '')), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', '')]):
            app = create_app(self.store.database.with_name('news.db'), discussion_database_url='fixture')
            process_one(self.store, now=int(now.timestamp()))
        client = app.test_client()
        self.assertIn(b'Wyoming Regional', client.get('/regional').data)
        self.assertIn(b'Regional Test', client.get('/regional/mma?state=wy').data)
        self.assertIn(b'data-regional-action="ticket_click"', client.get(f'/regional/events/{slug}').data)
        story = client.get(f'/regional/events/{slug}/stories/regional-card-preview')
        self.assertEqual(story.status_code, 200)
        self.assertIn(b'Alice Red vs. Bob Blue', story.data)

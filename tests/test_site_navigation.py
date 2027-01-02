from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bs4 import BeautifulSoup

from app import create_app
from regional_sources import REGIONAL_STATES
from regional_polls import matchup_for


class SiteNavigationTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.client = create_app(Path(folder) / 'news.db', discussion_database_url='').test_client()

    def test_shared_pages_and_deep_links_have_internal_destinations(self):
        card = '/regional/events/battle-at-the-hive-5'
        for path, parent in [
            (card, '/regional/states/ca?sport=mma'),
            (card + '/stories/first-time-fan', card),
            ('/amateur/events/boxing-692278', '/regional/states/ca?sport=boxing'),
            ('/regional/friday/2026-12-11', '/regional'),
        ]:
            with self.subTest(path=path):
                response = self.client.get(path, headers={'Referer': 'https://outside.example/'})
                self.assertEqual(response.status_code, 200)
                nav = BeautifulSoup(response.data, 'html.parser').select_one('nav.site-nav')
                self.assertEqual(nav.select_one('[data-back]')['href'], parent)
                self.assertEqual(nav.select_one('[data-regional-home]')['href'], '/regional')
                self.assertEqual(nav.select_one('[data-regional-home]').get_text(strip=True), 'National Fight Map')
                if '/events/' in path:
                    sport = 'Boxing' if 'boxing' in path else 'MMA'
                    state_link = nav.select_one('a[aria-current="location"]')
                    self.assertEqual(state_link.get_text(strip=True), 'California ' + sport)
                    self.assertEqual(state_link['href'], '/regional/states/ca?sport=' + sport.lower())
                self.assertEqual(nav.find('a', href='/#fight-news').get_text(strip=True), 'Fight News')

        page = BeautifulSoup(self.client.get('/').data, 'html.parser')
        self.assertIsNotNone(page.select_one('main#fight-news'))
        self.assertEqual([a.get_text(strip=True) for a in page.select('.site-nav a')],
                         ['Home', 'MMA', 'Boxing', 'Regional'])
        for link in page.select('.home-sport-tab'):
            self.assertEqual(link['href'], '/#' + link['aria-controls'])
            self.assertIsNotNone(page.select_one('#' + link['aria-controls']))
        self.assertEqual([h.get_text(strip=True) for h in page.select('#fight-news h2')],
                         ['MMA News', 'Boxing News'])

    def test_public_pages_share_one_theme_and_official_banner_and_keep_their_heading(self):
        card = '/regional/events/battle-at-the-hive-5'
        poll = card + '/picks/' + matchup_for('John Parreira', 'Daniel Stonefield').key
        for path in ['/', '/regional/boxing', card, card + '/stories/first-time-fan',
                     poll, '/regional/friday/2026-12-11', '/unknown']:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404 if path == '/unknown' else 200)
                page = BeautifulSoup(response.data, 'html.parser')
                navigation_script = page.head.select_one('script[src="/static/site_navigation.js"]')
                self.assertEqual(navigation_script.get('blocking'), 'render' if path == '/regional/boxing' else None)
                self.assertIn('public-site', page.body.get('class', []))
                self.assertIsNotNone(page.select_one('link[rel=stylesheet][href="/static/public-site.css"]'))
                [banner] = page.select('header.home-masthead')
                [brand] = banner.select('.home-brand')
                self.assertEqual(brand.get_text(' ', strip=True).casefold(), 'hotdog fighting')
                [frank] = page.select('img[src="/static/flying-frank.png"]')
                self.assertEqual(banner.select_one('.home-frank img'), frank)
                [heading] = page.select('h1')
                if path == '/':
                    self.assertEqual(banner.h1, heading)
                else:
                    self.assertIsNotNone(banner.select_one('a[href="/"][aria-label="Hotdog Fighting home"]'))
                    self.assertEqual(page.main.h1, heading)
                self.assertIsNone(page.select_one('a[href^="/interview-desk"]'))

    def test_error_page_preserves_method_response_without_third_party_scripts(self):
        response = self.client.post('/')
        self.assertEqual(response.status_code, 405)
        self.assertIn('GET', response.headers['Allow'])
        self.assertNotIn(b'analytics.js', response.data)
        self.assertIn(b'Main navigation', response.data)

    def test_each_regional_sport_link_works_on_first_visit_without_javascript(self):
        index = BeautifulSoup(self.client.get('/regional/mma').data, 'html.parser')
        sport_links = index.select('[data-calendar-sport]')
        self.assertEqual([link['href'] for link in sport_links], ['/regional/mma', '/regional/boxing'])
        for link in sport_links:
            with self.subTest(path=link['href']):
                fresh = self.client.application.test_client()
                page = BeautifulSoup(fresh.get(link['href']).data, 'html.parser')
                selected = page.select_one('[data-calendar-sport][aria-current="page"]')
                self.assertEqual(selected['href'], link['href'])
                panel = page.find(id=selected['aria-controls'])
                self.assertFalse(panel.has_attr('hidden'))
                for jump in panel.select('[data-regional-action="jump_section"]'):
                    path, fragment = jump['href'].split('#')
                    self.assertEqual(path, link['href'])
                    self.assertIsNotNone(panel.find(id=fragment))

    def test_fight_map_is_the_state_selector_and_links_to_the_regional_calendars(self):
        page = BeautifulSoup(self.client.get('/regional').data, 'html.parser')
        self.assertEqual([(a.get_text(strip=True), a['href']) for a in page.select('.site-nav a')],
                         [('Fight News', '/#fight-news')])
        self.assertIsNone(page.select_one('.atlas-directory, .atlas-intro, .atlas-mobile-picker'))
        self.assertEqual(page.select_one('.atlas-map-head').get_text(strip=True), 'United States')
        self.assertEqual(len(page.select('svg defs path[id^="shape-"]')), 50)
        self.assertEqual(len(page.select('[data-panel]:not([inert])')), 1)
        states = {a['data-pick']: a['href'] for a in page.select('.atlas-hit')}
        self.assertEqual(set(states), set(REGIONAL_STATES))
        for code, path in states.items():
            with self.subTest(state=code):
                panel = page.select_one(f'[data-panel="{code}"]')
                self.assertEqual(panel.select_one('.atlas-open')['href'], path)
                calendar = BeautifulSoup(self.client.get(path).data, 'html.parser')
                self.assertEqual(path, f'/regional/states/{code}')
                self.assertEqual(calendar.h1.get_text(' ', strip=True), panel.h2.get_text(strip=True) + ' Regional Fights')
                self.assertEqual(calendar.main['data-regional-state'], code)
                self.assertIsNotNone(calendar.select_one('#goldState[d]'))
                self.assertIsNotNone(calendar.select_one('#regional-state-data'))
                self.assertEqual([(a.get_text(strip=True), a['href']) for a in calendar.select('.site-nav a')],
                                 [('Fight News', '/#fight-news'), ('National Fight Map', '/regional')])
                self.assertIsNone(calendar.select_one('#toolbar a[href="/regional"]'))
                banner = panel.select_one('h2 .atlas-state-banner')
                state_banner = calendar.select_one('#toolbar + .state-identity-banner')
                if code == 'ca':
                    self.assertTrue(banner['src'].endswith('/california-ringside.webp'))
                    self.assertEqual(state_banner['src'], banner['src'])
                    self.assertIn('california', calendar.h1['class'])
                    with self.client.get(banner['src']) as image:
                        self.assertEqual(image.status_code, 200)
                else:
                    self.assertIsNone(banner)
                    self.assertIsNone(state_banner)
                    self.assertNotIn('california', calendar.h1['class'])

    def test_nevada_cards_stay_in_their_state_and_link_back_to_it(self):
        nevada = BeautifulSoup(self.client.get('/regional/boxing?state=nv').data, 'html.parser')
        self.assertEqual(nevada.h1.get_text(strip=True), 'Nevada Regional Fights')
        self.assertEqual(nevada.select_one('.site-nav [data-regional-home]')['href'], '/regional')
        self.assertEqual(nevada.select_one('[data-calendar-sport="mma"]')['href'], '/regional/mma?state=nv')
        self.assertFalse(nevada.select_one('#amateur-boxing').has_attr('hidden'))
        self.assertEqual({row['data-event-slug'] for row in nevada.select('.regional-card')}, {
            'nv-lfa-248', 'nv-operation-knockout-15', 'boxing-860643', 'boxing-931481',
            'nv-king-of-the-cage-future-legends-70',
            'nv-mma-f5ce6675e65e7cb0d571', 'nv-mma-d62e51e891167fb456df', 'nv-mma-1290ff7dfe1b8677440f',
        })
        self.assertIsNotNone(nevada.select_one('[data-event-slug="boxing-860643"] time[datetime="2026-12-12"]'))
        self.assertIsNone(nevada.select_one('#amateur-boxing .feed-story[data-event-slug="nv-lfa-248"]'))
        link = nevada.select_one('[data-event-slug="nv-lfa-248"] .regional-card-link')
        response = self.client.get(link['href'])
        self.assertEqual(response.status_code, 200)
        card = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual(card.select_one('[data-back]')['href'], '/regional/states/nv?sport=mma')
        self.assertEqual(card.select_one('.site-nav [aria-current]')['href'], '/regional/states/nv?sport=mma')
        self.assertEqual(card.select_one('.site-nav [aria-current]').get_text(strip=True), 'Nevada MMA')
        self.assertEqual(card.select_one('.site-nav [data-regional-home]')['href'], '/regional')
        self.assertIsNotNone(card.select_one('.regional-breadcrumbs a[href="/regional/states/nv?sport=mma"]'))
        self.assertEqual(len(card.select('.promoter-bout-list li')), 12)
        self.assertFalse(card.select('.promoter-bout-list a[href=""]'))
        self.assertIn('Professional bout card', card.get_text())
        california = BeautifulSoup(self.client.get('/regional/mma').data, 'html.parser')
        self.assertEqual(california.h1.get_text(' ', strip=True), 'California Regional Fights')
        self.assertIsNone(california.select_one('[data-event-slug="nv-lfa-248"]'))

    def test_nevada_lineups_have_their_sources_and_use_existing_event_urls(self):
        for slug, selector, count, matchup, source in [
            ('nv-mma-f5ce6675e65e7cb0d571', '.promoter-bout-list li', 10,
             'Abe Alsaghir vs. Jacob Rosales', 'Official XFC fight card'),
            ('nv-mma-d62e51e891167fb456df', '.amateur-bout-list li', 12,
             'Namo Fazil vs. John Simón', 'Tuff-N-Uff fight results'),
            ('nv-mma-1290ff7dfe1b8677440f', '.amateur-bout-list li', 11,
             'Vince Morales vs. Daniel Lacerda', 'Nevada Athletic Commission results'),
            ('nv-operation-knockout-15', '.amateur-bout-list li', 7,
             'Manny Salazar vs. Izech Felise', 'Combat Registry bout card'),
        ]:
            with self.subTest(slug=slug):
                response = self.client.get('/regional/events/' + slug)
                self.assertEqual(response.status_code, 200)
                card = BeautifulSoup(response.data, 'html.parser')
                self.assertEqual(len(card.select(selector)), count)
                self.assertIn(matchup, ' '.join(card.stripped_strings))
                self.assertTrue(any(source in link.get_text() for link in card.select('.lineup-source')))
                self.assertNotIn('No public bout lineup', card.get_text())

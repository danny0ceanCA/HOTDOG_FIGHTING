import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from amateur_coverage import ARTICLES_BY_EVENT
from amateur_events import (
    AMATEUR_EVENTS, BOXING_URL, CAMO_URL, brief_submission_cards, cached_amateur_events, parse_camo, parse_usa_boxing,
    refresh_amateur_events, refresh_amateur_lineups,
)
from app import create_app


CAMO = '''
<a href="/events/california-card">
  <div><span>Dec</span><span>11</span><span>2099</span></div>
  <div><p>California Card</p><p>Hard Rock Live · Wheatland, CA</p></div>
  <div><span data-slot="badge">pro am</span></div>
</a>
'''
BOXING = '''
<div class="card-body">
  <h6 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=101">California Boxing</a></h6>
  <p>12/12/2099 - 12/13/2099<br>(San Jose, CA)</p>
</div>
<div class="card-body">
  <h6 class="card-title"><a href="/wp15/Events2/ViewEvt-wp.php?EventID=102">Nevada Boxing</a></h6>
  <p>12/12/2099<br>(Reno, NV)</p>
</div>
'''

CAMO_LINEUP = '''
<h1>California Card</h1>
<h2>Bout Card</h2>
<div data-slot="card">
    <p title="Red Corner"><span>Red Fighter</span></p>
    <p>Bout <!-- -->2</p>
    <span data-slot="badge">Club Title</span>
    <p>135 lbs · 3 × 2:00</p>
    <a href="/fighters/1234-abcd"><div>
        <template id="P:2"></template>
        <p class="italic text-muted-foreground">Blue nickname</p>
        <template id="P:4"></template>
    </div></a>
</div>
<div hidden id="S:2"><p title="Blue Corner">Blue Fighter</p></div>
<div hidden id="S:4"><p class="text-muted-foreground">Fresno, CA · <span>2–1–0</span></p></div>
<script>$RS("S:2","P:2")</script>
<script>$RS("S:4","P:4")</script>
<div hidden id="S:3">
    <div data-slot="card">
        <p title="Red Corner">Another Fighter</p>
        <p>Bout 5</p>
        <div><p title="Blue Corner">Other Fighter</p></div>
    </div>
</div>
'''


class AmateurCalendarTests(unittest.TestCase):
    def test_shared_feed_cannot_restore_a_replaced_opponent_to_final_brief_assignments(self):
        slug = 'battle-at-the-hive-5'
        card = dict(name='Battle at the Hive 5', date='2026-12-11')
        stale = [dict(red='Colin Phillips', blue='Adam Post')]
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'news.db'
            app = create_app(db, discussion_database_url='')
            app.extensions['nationwide'] = Mock(cards=Mock(return_value={slug: ('mma', card)}),
                                               lineups=Mock(return_value={slug: stale}))
            with app.app_context():
                bouts = brief_submission_cards(db)[slug]['bouts']
        self.assertEqual(len(bouts), 10)
        opponents = {red: blue for red, blue, *_ in bouts}
        self.assertEqual(opponents['Colin Phillips'], 'Adrian Gonzalez Madrigal')

    def test_hotdog_friday_marks_only_cards_starting_on_friday_in_both_sports(self):
        dates = [('Thursday tournament', 10, 11), ('Friday card', 11, 11), ('Saturday card', 12, 12)]
        fixtures = {
            sport: [dict(seeds[0], name=name, date=date(2026, 12, start), end_date=date(2026, 12, end),
                         url=f'https://example.org/events/{sport}-{start}?EventID={start}')
                    for name, start, end in dates]
            for sport, seeds in AMATEUR_EVENTS.items()
        }
        with tempfile.TemporaryDirectory() as directory, patch.dict(AMATEUR_EVENTS, fixtures):
            client = create_app(Path(directory) / 'test.db').test_client()
            with patch('app.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 9)
                page = BeautifulSoup(client.get('/regional/mma').data, 'html.parser')
        for sport in ('mma', 'boxing'):
            with self.subTest(sport=sport):
                fixture_names = {name for name, _, _ in dates}
                rows = [row for row in page.select(f'#amateur-{sport} .regional-card')
                        if row.h3.get_text(strip=True) in fixture_names]
                self.assertEqual([row.h3.get_text(strip=True) for row in rows], [name for name, _, _ in dates])
                self.assertEqual([[mark.get_text(' ', strip=True) for mark in row.select('.friday-mark')]
                                  for row in rows], [[], ['Hotdog Friday'], []])

    def test_calendar_keeps_ongoing_events_upcoming_and_orders_each_section(self):
        seed = AMATEUR_EVENTS['boxing'][0]
        cards = [dict(seed, name=title, date=date(2026, 12, start), end_date=date(2026, 12, end),
                      url=f'https://example.org/calendar?EventID={index}')
                 for index, (title, start, end) in enumerate([
                     ('Next card', 18, 18), ('Earlier card', 1, 1),
                     ('Ongoing tournament', 9, 11), ('Most recent card', 8, 9),
                 ])]
        with tempfile.TemporaryDirectory() as directory, patch.dict(AMATEUR_EVENTS, boxing=cards):
            client = create_app(Path(directory) / 'test.db').test_client()
            with patch('app.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 11)
                page = BeautifulSoup(client.get('/regional/boxing').data, 'html.parser')
        boxing = page.find(id='amateur-boxing')
        for section, expected in [('upcoming', ['Ongoing tournament', 'Next card']),
                                  ('past', ['Most recent card', 'Earlier card'])]:
            with self.subTest(section=section):
                rows = boxing.select(f'[data-regional-section="{section}"] .regional-card h3')
                self.assertEqual([row.get_text(strip=True) for row in rows], expected)

    def test_559_fights_duplicate_consolidates_event_and_articles(self):
        canonical = 'mma-559-fights-130-mun6f9ok'
        duplicate = 'registry-399dcc25-39ab-44ee-baba-4e1d02354e5e'
        card = dict(name='559 Fights 130', date='2027-01-08', state='ca',
                    venue='Visalia Convention Center', source='CAMO',
                    url='https://camomma.org/events/559-fights-130-mun6f9ok')
        cards = {canonical: ('mma', card), duplicate: ('mma', dict(card, source='Combat Registry'))}
        story = dict(title='Registry-only article', type='Feature', summary='An existing story.',
                     body='Published on the registry listing.', published_on='2026-12-15')
        shared_articles = {duplicate: {'registry-story': story}}
        with tempfile.TemporaryDirectory() as directory:
            app = create_app(Path(directory) / 'test.db')
            app.extensions['nationwide'] = Mock(
                cards=Mock(return_value=cards), card=Mock(side_effect=cards.get),
                articles=Mock(return_value=shared_articles), lineups=Mock(return_value={}), lineup=Mock(return_value=None),
            )
            client = app.test_client()
            with patch('app.datetime') as clock:
                clock.now.return_value = datetime(2026, 12, 16)
                calendar = BeautifulSoup(client.get('/regional/mma?state=ca').data, 'html.parser')
            links = [link['href'] for link in calendar.select('.regional-card h3 a')]
            self.assertEqual(links.count(f'/regional/events/{canonical}'), 1)
            self.assertNotIn(f'/regional/events/{duplicate}', links)
            old_article = f'/regional/events/{duplicate}/stories/registry-story'
            article = f'/regional/events/{canonical}/stories/registry-story'
            article_links = [link['href'] for link in calendar.select('.story-title')]
            self.assertEqual(article_links.count(article), 1)
            self.assertNotIn(old_article, article_links)
            response = client.get(f'/regional/events/{duplicate}')
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response.location, f'/regional/events/{canonical}')
            self.assertIn(article.encode(), client.get(response.location).data)
            response = client.get(old_article)
            self.assertEqual((response.status_code, response.location), (301, article))
            self.assertIn(b'Registry-only article', client.get(article).data)

    def test_shared_story_links_to_the_event_with_the_current_venue(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            client = create_app(db_file).test_client()
            event_path = '/regional/events/battle-at-the-hive-5'
            story_path = event_path + '/stories/first-time-fan'
            old_venue = 'The Hornets Nest at Sacramento State, Sacramento'
            self.assertIn(old_venue.encode(), client.get(event_path).data)

            listing = CAMO.replace('california-card', 'fxc-battle-at-the-hive-4-muq40uhr')
            with patch('amateur_events.fetch_html', side_effect=[listing, BOXING]):
                refresh_amateur_events(db_file)
            moved_venue = 'Convention Center · Sacramento, CA'
            with patch('amateur_events.fetch_html', side_effect=[
                listing.replace('Hard Rock Live · Wheatland, CA', moved_venue), BOXING,
            ]):
                refresh_amateur_events(db_file)

            visitor = create_app(db_file).test_client()
            story = BeautifulSoup(visitor.get(story_path).data, 'html.parser')
            sidebar = story.select_one('.story-event')
            self.assertNotIn(old_venue, sidebar.get_text())
            self.assertNotIn(moved_venue, sidebar.get_text())
            linked_event = sidebar.select_one('.story-event-button')['href']
            self.assertEqual(linked_event, event_path)
            for path in [linked_event, event_path.replace('/regional/', '/amateur/')]:
                with self.subTest(path=path):
                    response = visitor.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(moved_venue, response.get_data(as_text=True))
                    self.assertNotIn(old_venue, response.get_data(as_text=True))
            event = BeautifulSoup(visitor.get(event_path).data, 'html.parser')
            self.assertIn(moved_venue, event.select_one('meta[property="og:description"]')['content'])

    def test_regional_stories_keep_their_layout_and_sport_after_calendar_refresh(self):
        cases = (
            ('mma', 'mma-california-card', 'California Card'),
            ('boxing', 'boxing-101', 'California Boxing'),
        )
        stories = {slug: {'preview': dict(type='Card preview', title=f'Inside {name}',
                                          summary='The preview.', body='The full story.',
                                          published_on='2026-12-03')}
                   for _, slug, name in cases}
        with tempfile.TemporaryDirectory() as directory, patch.dict(ARTICLES_BY_EVENT, stories):
            db_file = Path(directory) / 'test.db'
            create_app(db_file)
            with patch('amateur_events.fetch_html', side_effect=[CAMO.replace('2099', '2000'), BOXING]):
                refresh_amateur_events(db_file)
            with patch('amateur_events.fetch_html', side_effect=[CAMO.replace('california-card', 'next-card'), BOXING]):
                refresh_amateur_events(db_file)
            self.assertFalse(any(card['url'].endswith('/california-card')
                                 for card in cached_amateur_events(db_file)['mma']))
            client = create_app(db_file).test_client()
            for sport, slug, name in cases:
                with self.subTest(sport=sport):
                    event_path = f'/regional/events/{slug}'
                    story_path = event_path + '/stories/preview'
                    index_path = f'/regional/{sport}'
                    index = BeautifulSoup(client.get(index_path).data, 'html.parser')
                    event = BeautifulSoup(client.get(event_path).data, 'html.parser')
                    self.assertEqual(event.select_one('.event-page-label').text, 'EVENT PAGE')
                    self.assertEqual(event.select_one('.event-page-label + h1').text, name)
                    self.assertEqual(event.select_one('.event-stories-title h3').text, 'Articles')
                    for panel in (index.find(id=f'amateur-{sport}'), event.select_one('[aria-labelledby="coverage-heading"]')):
                        heading_link = panel.find('a', href=story_path)
                        self.assertIsNotNone(heading_link)
                        card = heading_link.find_parent('article', class_='regional-story-card')
                        self.assertIsNotNone(card.find('time', datetime='2026-12-03'))
                        self.assertEqual(card.select_one('[data-share-path]')['data-share-path'], story_path)
                    story = BeautifulSoup(client.get(story_path).data, 'html.parser')
                    self.assertIsNone(story.select_one('.event-page-label'))
                    self.assertIsNotNone(story.find('link', href='/static/regional-articles.css'))
                    self.assertEqual(story.select_one('.story-hero h1').get_text(strip=True), f'Inside {name}')
                    self.assertIsNotNone(story.select_one('.regional-breadcrumbs').find(
                        'a', href=f'/regional/states/ca?sport={sport}'))
                    self.assertIsNotNone(story.select_one('.story-dateline').find('time', datetime='2026-12-03'))
                    self.assertEqual(story.select_one('[data-share-path]')['data-share-path'], story_path)
                    self.assertEqual(story.select_one('.story-event-name').get_text(strip=True), name)
                    self.assertIsNone(story.select_one('.story-event time, .story-dateline a[href="#discussion"]'))
                    [event_link] = story.select('.story-event a')
                    self.assertEqual(event_link.get_text(strip=True), 'View event page')
                    self.assertEqual(event_link['href'], event_path)
                    self.assertIsNotNone(story.select_one('#discussion form'))

    def test_parsers_keep_california_events_and_pro_am_label(self):
        mma = parse_camo(CAMO + CAMO.replace('Wheatland, CA', 'Reno, NV'))
        self.assertEqual(len(mma), 1)
        self.assertEqual(mma[0]['details'], 'Pro-am card')
        boxing = parse_usa_boxing(BOXING)
        self.assertEqual([card['name'] for card in boxing], ['California Boxing'])
        self.assertEqual(boxing[0]['end_date'], '2099-12-13')

    def test_refresh_updates_dates_and_keeps_last_good_source(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            app = create_app(db_file)
            with patch('amateur_events.fetch_html', side_effect=[CAMO, BOXING]):
                self.assertEqual(refresh_amateur_events(db_file), {'mma': 1, 'boxing': 1})
            moved = BOXING.replace('12/12/2099 - 12/13/2099', '12/18/2099')
            with patch('amateur_events.fetch_html', side_effect=[OSError(), moved]):
                self.assertEqual(refresh_amateur_events(db_file), {'mma': None, 'boxing': 1})
            self.assertEqual(cached_amateur_events(db_file)['boxing'][0]['date'], '2099-12-18')
            with patch('amateur_events.fetch_html') as fetch:
                response = app.test_client().get('/amateur')
                fetch.assert_not_called()
            self.assertIn(b'California Card', response.data)
            self.assertIn(b'California Boxing', response.data)
            self.assertNotIn(b'Nevada Boxing', response.data)

    def test_camo_imports_all_upcoming_pages_and_preserves_them_on_incomplete_refresh(self):
        next_link = '<a href="/events?page=2">Next</a>'
        first = CAMO + '<a href="/events?tab=past">Past</a>' + next_link
        extra_card = CAMO.replace('california-card', 'february-card')
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            with patch('amateur_events.fetch_html', side_effect=[first, CAMO + extra_card, BOXING]) as fetch:
                self.assertEqual(refresh_amateur_events(db_file), {'mma': 2, 'boxing': 1})
                self.assertEqual([args.args[0] for args in fetch.call_args_list],
                                 [CAMO_URL, CAMO_URL + '?page=2', BOXING_URL])
            expected = cached_amateur_events(db_file)['mma']
            self.assertEqual([card['url'] for card in expected],
                             [CAMO_URL + '/california-card', CAMO_URL + '/february-card'])
            for responses in ([first, TimeoutError(), BOXING],
                              [first, CAMO + next_link, BOXING],
                              [CAMO + '<a href="https://elsewhere.example/events?page=2">Next</a>', BOXING]):
                with self.subTest(responses=len(responses)), patch('amateur_events.fetch_html', side_effect=responses):
                    self.assertEqual(refresh_amateur_events(db_file), {'mma': None, 'boxing': 1})
                    self.assertEqual(cached_amateur_events(db_file)['mma'], expected)

    def test_streamed_camo_bouts_are_cached_and_rendered(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            client = create_app(db_file).test_client()
            with patch('amateur_events.fetch_html', side_effect=[CAMO, BOXING]):
                refresh_amateur_events(db_file)
            with patch('amateur_events.fetch_html', return_value=CAMO_LINEUP):
                refresh_amateur_lineups(db_file)
            path = '/regional/events/mma-california-card'
            with patch('amateur_events.fetch_html', side_effect=OSError()):
                refresh_amateur_lineups(db_file)
                # Event pages only read the cached lineup.
                response = client.get(path)
            page = BeautifulSoup(response.data, 'html.parser')
            self.assertEqual([item['id'] for item in page.select('.amateur-bout-list li')],
                             ['bout-2', 'bout-5'])
            first = page.select_one('#bout-2')
            self.assertEqual(first.get_text(' ', strip=True), 'Red Fighter vs. Blue Fighter 135 lb')
            panel = page.find(id=first.select_one('.fight-row')['aria-controls'])
            self.assertIn('2–1–0 Fresno, CA', panel.get_text(' ', strip=True))
            self.assertIsNotNone(panel.select_one('a[href="https://camomma.org/fighters/1234-abcd"]'))
            self.assertIn('135 lbs · 3 × 2:00 · Club Title', panel.get_text(' ', strip=True))
            self.assertIn('Another Fighter vs. Other Fighter', page.select_one('#bout-5').get_text(' ', strip=True))
            calendar = BeautifulSoup(client.get('/regional/mma').data, 'html.parser')
            lineup = calendar.select_one(f'#amateur-mma a[href="{path}#bout-card-heading"]')
            self.assertEqual(lineup.get_text(strip=True), '2 listed bouts')
            self.assertIsNotNone(page.find(id='bout-card-heading'))
            self.assertIsNone(calendar.select_one('#amateur-boxing .regional-card a[href$="#bout-card-heading"]'))

    def test_imported_cards_have_separate_pages_and_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / 'test.db'
            client = create_app(db_file).test_client()
            past_camo = CAMO.replace('2099', '2000')
            with patch('amateur_events.fetch_html', side_effect=[past_camo, BOXING]):
                refresh_amateur_events(db_file)
            regional = BeautifulSoup(client.get('/regional/mma').data, 'html.parser')
            mma_path = '/regional/events/mma-california-card'
            boxing_path = '/regional/events/boxing-101'
            links = regional.select('.regional-card h3 a[data-regional-action="open_event"]')
            self.assertTrue({mma_path, boxing_path} <= {link['href'] for link in links})
            self.assertIsNotNone(regional.select_one('#amateur-mma .past-cards:not([open])').find('a', href=mma_path))
            self.assertIsNotNone(regional.select_one(
                f'#amateur-boxing [data-regional-section="upcoming"] .regional-card a[href="{boxing_path}"]'))

            boxing = BeautifulSoup(client.get(boxing_path).data, 'html.parser')
            self.assertEqual(boxing.h1.get_text(strip=True), 'California Boxing')
            self.assertIsNotNone(boxing.find('time', datetime='2099-12-13'))
            self.assertIsNotNone(boxing.find('a', href=parse_usa_boxing(BOXING)[0]['url']))
            self.assertEqual(boxing.select_one('[data-share-path]')['data-share-path'], boxing_path)
            self.assertIn('No interviews or articles have been published for this card yet.', boxing.get_text())
            self.assertEqual(boxing.select_one('#bout-card-heading').get_text(strip=True), 'Bout Lineup')
            self.assertIn('No public bout lineup is available for this event.', boxing.get_text())
            self.assertEqual(client.get('/regional/events/boxing-102').status_code, 404)

            article = dict(type='Match preview', title='A boxing card preview', summary='Preview summary.',
                           body='Preview article.')
            story_path = boxing_path + '/stories/match-preview'
            with patch.dict(ARTICLES_BY_EVENT, {'boxing-101': {'match-preview': article}}):
                self.assertIn(story_path.encode(), client.get('/regional/boxing').data)
                self.assertIn(story_path.encode(), client.get(boxing_path).data)
                self.assertNotIn(story_path.encode(), client.get(mma_path).data)
                self.assertIn(b'Preview article.', client.get(story_path).data)
                self.assertEqual(client.get(mma_path + '/stories/match-preview').status_code, 404)

            replacement = CAMO.replace('california-card', 'replacement-card').replace(
                'California Card', 'Replacement Card')
            with patch('amateur_events.fetch_html', side_effect=[replacement, BOXING]):
                refresh_amateur_events(db_file)
            client = create_app(db_file).test_client()
            self.assertNotIn(mma_path.encode(), client.get('/regional/mma').data)
            self.assertEqual(client.get(mma_path).status_code, 200)

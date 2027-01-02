import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import time

from bs4 import BeautifulSoup

from app import create_app
from amateur_coverage import ARTICLES_BY_EVENT
from event_matchups import lineup_weight
from interview_preview import register_interview_desk
from matchup_videos import youtube_id
from regional_polls import matchup_for


class LineupWeightTests(TestCase):
    def test_only_reported_weights_and_classes(self):
        for details, weight in [
            ('Main card · Bantamweight (135 lb)', '135 lb'),
            ('Pro kickboxing · 4 oz gloves · 205 lbs', '205 lb'),
            ('Catchweight · 68.5kg', '68.5 kg'),
            ('3 scheduled rounds · Light-heavyweight Division', 'Light Heavyweight'),
            ("Women's Strawweight Bout", 'Strawweight'),
            ('Super welterweight title · 8 rounds', 'Super Welterweight'),
            ('145–155 lb', ''), ('144.5 lb vs. 145 lb', ''),
            ('3 × 2:00 · Club Title', ''), (None, ''),
        ]:
            with self.subTest(details=details):
                self.assertEqual(lineup_weight(details), weight)


class EventMatchups(TestCase):
    slug = 'mma-unf-37-mv5sus8m'
    path = '/regional/events/' + slug
    pair = ('Diego Sanchez', 'Brendan Farnsworth')
    other = ('Brayan Ramirez', 'Nurlan Kismetollayev')

    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.app = create_app(folder / 'public.db', discussion_database_url='')
        self.app.testing = True
        self.client = self.app.test_client()
        self.rows = [dict(number=n, red=r, blue=b, details='MMA')
                     for n, (r, b) in enumerate((self.pair, self.other),1)]
        self.enterContext(patch('regional_discussion.cached_amateur_lineup', return_value=self.rows))

    def page(self, path=None):
        resp = self.client.get(path or self.path)
        self.assertEqual(resp.status_code, 200)
        return BeautifulSoup(resp.data, 'html.parser')

    def test_event_lands_on_all_stories_even_with_videos(self):
        page = self.page()
        header = page.select_one('header.event-banner')
        self.assertEqual(header.select_one('.event-page-label').text, 'EVENT PAGE')
        self.assertEqual(header.h1.text, 'UNF 37')
        self.assertEqual(header.select_one('.event-promotion').text, 'Up Next Fighting')
        self.assertIn('Burbank Marriott', header.text)
        self.assertEqual(header.time['datetime'], '2026-12-19')
        self.assertEqual(header.select_one('[data-share-path]')['data-share-path'], self.path)
        self.assertIsNotNone(page.select_one('.fight-reads .coverage-pager[hidden]'))
        self.assertFalse(page.select('.fight-more'))
        self.assertFalse(page.select('.fight-panel:not([hidden]), .fight-ballot:not([hidden]), .fight-row[aria-current]'))
        self.assertIn('Interviews (4)', page.select_one('.interview-switch').text)
        self.assertEqual(page.select_one('.event-stories-title h3').text, 'Articles')
        self.assertEqual(page.select_one('.story-filters [aria-pressed=true]').text, 'Articles')
        self.assertEqual(len(page.select('#event-stories [data-interview]')), 4)
        self.assertFalse(page.select('.fight-story .interview-mic'))
        self.assertEqual(len(page.select('#event-stories li')), len(page.select('.fight-story')))
        self.assertFalse(page.select('.fight-related .fight-story'))
        self.assertEqual(len(page.select('.fight-reads:has(.fight-related):has(.fight-others)')), 1)

        first = page.select_one('#bout-1 .fight-row')
        pair = matchup_for(*self.other)
        self.assertNotEqual(first['data-select-fight'], pair.key)
        self.app.extensions['matchup_videos'].put(self.path, pair.key, pair.red_id,
                                                 self.other[0], 'Interview', 'abc123XYZ_1')
        landing = self.page()
        self.assertFalse(landing.select('.fight-detail:not([hidden]), .fight-ballot:not([hidden])'))
        self.assertIn('Interviews (5)', landing.select_one('.interview-switch').text)
        self.assertEqual(landing.select_one('.story-filters [aria-pressed=true]').text, 'Articles')
        clip = landing.select_one('#event-clips a')
        self.assertEqual(clip.get_text(strip=True), 'Interview')
        self.assertIn('Video interview', clip['aria-label'])
        self.assertEqual(clip['href'], landing.select_one('#bout-2 .fight-row')['href'])
        self.assertEqual(self.page(clip['href']).select_one('.fight-panel:not([hidden])')['data-fight'], pair.key)
        self.assertEqual(self.page(first['href']).select_one('.fight-panel:not([hidden])')['data-fight'],
                         first['data-select-fight'])

    def test_state_video_opens_current_bout_and_omits_replaced_pair(self):
        pair = matchup_for(*self.other)
        videos = self.app.extensions['matchup_videos']
        videos.put(self.path, pair.key, pair.red_id, self.other[0], 'Video with Brayan', 'abc123XYZ_1')
        videos.put(self.path, 'old', pair.red_id, self.other[0], 'Replaced matchup', 'abc123XYZ_2')

        def clips(state):
            with patch('matchup_videos.cached_amateur_lineup', return_value=self.rows):
                page = self.page('/regional/states/' + state)
            stories = json.loads(page.select_one('#regional-state-data').string)['stories']
            return [story for story in stories if story.get('video')]

        clip, = clips('ca')
        self.assertTrue(clip['interview'])
        self.assertEqual(clip['link'], self.path + '?matchup=' + pair.key + '#matchup')
        self.assertEqual(clip['guest'], self.other[0])
        self.assertEqual(clips('tx'), [])
        videos.remove(self.path, pair.key, pair.red_id, 'abc123XYZ_1')
        self.assertEqual(clips('ca'), [])

    def test_reorder_share_alias_and_substitution(self):
        page = self.page()
        rows = page.select('a.fight-row')
        self.assertEqual(len(rows), 3)  # includes the promoter's extra match
        for a in rows:
            panel = self.page(a['href']).select_one('.fight-panel:not([hidden])')
            self.assertIn(panel.h2.text, a.get_text(' ',strip=True))
            self.assertFalse(panel.select('.fight-tools, [data-event-home], .share-link'))
            self.assertEqual(a['href'], self.path + '?matchup=' + panel['data-fight'] + '#matchup')
        link = page.select_one('#bout-1 a.fight-row')['href']
        self.rows[0].update(number=8, red=self.pair[1], blue=self.pair[0])
        self.rows.reverse()
        linked = self.page(link)
        self.assertIn(self.pair[1], linked.select_one('meta[property="og:title"]')['content'])
        active = linked.select_one('.fight-panel:not([hidden])')
        self.assertEqual(len(linked.select('.fight-related .fight-story')), 4)
        self.assertNotIn('Brayan Ramirez', active.text)
        self.assertEqual(linked.select_one('#bout-8 .fight-row')['href'],link)
        self.assertFalse(linked.select('.guest-entry, #interviews, .fight-kicker, .fight-filter, .story-excerpt'))
        self.assertEqual(linked.select_one('.fight-others h3').text, 'Articles')
        self.assertEqual(linked.select_one('.fight-related h3').text, 'Related articles')
        self.assertEqual(len(linked.select('.fight-reads [data-regional-action="open_interview"]')),4)
        self.assertFalse(linked.select('.fight-story .interview-mic'))
        titles = [link['href'] for link in linked.select('.fight-story')]
        self.assertEqual(len(titles), len(set(titles)))
        self.assertTrue(linked.select_one('.fight-side .fight-rail + .fight-ballot'))
        self.assertEqual(linked.select_one('.fight-ballot:not([hidden])')['data-ballot'],active['data-fight'])
        self.assertFalse(active.select('.bout-poll'))
        self.assertFalse(linked.select('[data-clip]'))
        self.assertTrue(linked.select_one('.bout-poll'))
        alias = link.replace(self.slug,'registry-d8c4681c-136b-496b-9542-3f9d33669228')
        self.assertEqual(self.client.get(alias).location, link.split('#')[0])
        self.rows[1]['blue']='New Opponent'
        updated = self.page(link)
        self.assertIsNotNone(updated.select_one('.fight-missing:not([hidden])'))
        self.assertFalse(updated.select('.fight-panel:not([hidden])'))
        self.assertNotEqual(updated.select_one('#bout-8 .fight-row')['href'],link)

    def test_placeholders_and_old_bout_do_not_receive_media(self):
        self.rows[0].update(red='TBD', details='3 scheduled rounds · Featherweight Division')
        self.rows[1]['red']='New Opponent'
        p = self.page()
        self.assertFalse(p.select_one('#bout-1 .fight-row'))
        self.assertEqual(p.select_one('#bout-1').get_text(' ', strip=True),
                         f'TBD vs. {self.pair[1]} Featherweight')
        self.assertFalse(p.select_one('[data-fights~="' + matchup_for('New Opponent',self.other[1]).key + '"]'))
        self.assertTrue(p.find(id='discussion'))

    def test_lineup_shows_only_names_and_weight_even_with_coverage(self):
        self.rows[0].update(details='170 lbs · 3 × 2:00')
        pair = matchup_for(*self.pair)
        self.app.extensions['matchup_videos'].put(self.path, pair.key, pair.red_id,
                                                  self.pair[0], 'Interview', 'abc123XYZ_1')
        page = self.page()
        self.assertEqual(page.select_one('#bout-1').get_text(' ', strip=True),
                         ' vs. '.join(self.pair) + ' 170 lb')
        self.assertEqual(page.select_one('#bout-2').get_text(' ', strip=True), ' vs. '.join(self.other))
        self.assertEqual(page.select_one('.promoter-bout-list li').get_text(' ', strip=True),
                         'Sergio Perez vs. Patrick Becker')
        selected = self.page(page.select_one('#bout-1 a')['href']).select_one('.fight-panel:not([hidden])')
        self.assertEqual(selected.select_one('.fight-details').text, self.rows[0]['details'])
        self.assertIsNotNone(selected.select_one('.fight-video'))

    def test_switching_bouts_moves_headlines_and_poll_without_duplicates(self):
        self.rows[0].update(red_fighter=dict(record='7–1–0', hometown='Vannuys, CA'),
                            blue_fighter=dict(record='6–1–0', hometown='Hawthorne, Ca'))
        first, second = [self.page(self.path+'?matchup='+matchup_for(*pair).key)
                         for pair in (self.pair, self.other)]
        self.assertEqual([el.text for el in first.select('.fight-profile span')], ['Van Nuys, CA','Hawthorne, CA'])
        for page, pair in ((first, self.pair), (second, self.other)):
            key = matchup_for(*pair).key
            self.assertEqual(page.select_one('.fight-ballot:not([hidden]) .bout-poll')['data-poll-key'], key)
            self.assertTrue(page.select('.fight-related .fight-story'))
            self.assertFalse(page.select('.fight-story small, .fight-reads .story-kicker'))
            self.assertTrue(all(key in li['data-fights'].split() for li in page.select('.fight-related li')))
            self.assertTrue(all(key not in li['data-fights'].split() for li in page.select('.fight-others li')))
        self.assertCountEqual([a['href'] for a in first.select('.fight-story')],
                              [a['href'] for a in second.select('.fight-story')])
        self.assertIn('Brendan Farnsworth Plans His Get-Back', first.select_one('.fight-related').text)
        self.assertIn('Brendan Farnsworth Plans His Get-Back', second.select_one('.fight-others').text)

    def test_interview_filter_includes_whole_card_when_viewing_one_matchup(self):
        selected = matchup_for(*self.pair)
        other = matchup_for(*self.other)
        self.app.extensions['matchup_videos'].put(
            self.path, other.key, other.red_id, self.other[0], 'Other bout video', 'abc123XYZ_1')
        path = self.path + '?matchup=' + selected.key
        for kind, count in [('Q&A', 2), ('Coach interview', 2), ('Report', 1)]:
            with self.subTest(kind=kind), patch.dict(ARTICLES_BY_EVENT, {self.slug: {
                'conversation': dict(type=kind, title='A conversation', published_on='2026-12-10',
                                     poll_pair=self.pair),
            }}):
                page = self.page(path)
                self.assertIn(f'Interviews ({count})', page.select_one('.interview-switch').text)
                self.assertEqual(page.select_one('#event-clips a')['data-select-fight'], other.key)
                self.assertEqual(len(page.select('.fight-reads [data-interview]')), count - 1)
                self.assertEqual(len(page.select('.fight-reads .story-filters')), 1)
                self.assertEqual(len(page.select('.fight-related .story-title')), 1)

    def test_event_without_interviews_offers_an_empty_interviews_view(self):
        with patch.dict(ARTICLES_BY_EVENT, {self.slug: {}}):
            page = self.page()
        self.assertIn('Interviews (0)', page.select_one('.interview-switch').text)
        self.assertIsNotNone(page.select_one('.no-interviews[hidden]'))
        self.assertFalse(page.select('.fight-reads [data-interview], #event-clips'))

    def test_approved_one_two_and_withdraw(self):
        videos = self.app.extensions['matchup_videos']
        pair = matchup_for(*self.pair)
        videos.put(self.path,pair.key,pair.red_id,self.pair[0],'First & second','abc123XYZ_1')
        first = self.page()
        self.assertEqual(len(first.select('.fight-clips button')),1)
        self.assertFalse(first.find('iframe'))
        self.assertNotIn('First & second', first.select_one('.fight-clips').text)
        self.assertIn('First & second', first.select_one('.fight-video')['aria-label'])
        videos.put(self.path,pair.key,pair.blue_id,self.pair[1],'Another','xyzABC456_7')
        second = self.page()
        self.assertEqual(len(second.select('.fight-clips button')),2)
        self.assertEqual([clip['data-corner'] for clip in second.select('.fight-video')], ['red', 'blue'])
        self.assertFalse(second.select('.fight-video strong'))
        self.assertEqual(len(second.select('.fight-video .fight-poster')), 2)
        self.assertEqual(len(second.select('#event-clips a')),2)
        selected = self.page(second.select_one('#event-clips a')['href'])
        self.assertEqual(len(selected.select('.fight-panel:not([hidden]) [data-clip]')),2)
        self.assertTrue(selected.select_one('#event-clips[hidden]'))
        self.assertFalse(second.select('.fight-guests, .guest-entry, .fight-kicker'))
        self.assertEqual(len(second.select('.fight-story')), len(first.select('.fight-story')))
        self.rows[0]['blue']='New Name'
        self.assertNotIn('abc123XYZ_1',str(self.page()))
        self.rows[0]['blue']=self.pair[1]
        self.assertEqual(videos.remove(self.path,pair.key,pair.red_id,'abc123XYZ_1'),1)
        remaining = self.page()
        self.assertNotIn('abc123XYZ_1',str(remaining))
        self.assertEqual(remaining.select_one('.fight-video')['data-corner'], 'blue')
        self.rows[0].update(red=self.pair[1], blue=self.pair[0])
        self.assertEqual(self.page().select_one('.fight-video')['data-corner'], 'red')

    def test_desk_auth_consent_and_sanitized_storage(self):
        self.enterContext(patch('interview_preview.settings',return_value=('', '')))
        register_interview_desk(self.app,'','test-owner')
        self.enterContext(patch('matchup_videos.cached_amateur_lineup',return_value=self.rows))
        path = '/interview-desk/'+self.slug+'/videos'
        self.assertEqual(self.client.get(path).status_code,403)
        with self.client.session_transaction() as session:
            session['interview_owner']=int(time.time())+60
        form = self.page(path)
        slot = form.select_one('option[value]:not([value=""])')['value']
        data = dict(slot=slot,title='A guest interview',url='https://youtu.be/abcdef12345?si=tracking')
        self.assertEqual(self.client.post(path,data=data).status_code,400)
        data['csrf']=form.select_one('[name=csrf]')['value']
        self.assertEqual(self.client.post(path,data=data).status_code,400)
        data['approved']='yes'
        self.assertEqual(self.client.post(path,data=data).status_code,303)
        self.assertIn('abcdef12345', str(self.page()))
        self.assertNotIn('si=tracking',str(self.page()))
        self.assertEqual(self.client.post(path,data={**data,'action':'remove','id':'abcdef12345'}).status_code,303)
        self.assertNotIn('abcdef12345',str(self.page()))

    def test_only_youtube_ids(self):
        for link in ['https://www.youtube.com/watch?v=abcXY_123-0&x=4','https://youtu.be/abcXY_123-0',
                     'https://youtube.com/shorts/abcXY_123-0']:
            self.assertEqual(youtube_id(link),'abcXY_123-0')
        for link in ['https://youtube.com.example/watch?v=abcXY_123-0','https://youtu.be/a',
                     'http://youtu.be/abcXY_123-0','https://youtube.com/watch?v=abcXY_123-0%22']:
            self.assertIsNone(youtube_id(link))

    def test_ufc_before_bouts_are_announced(self):
        card = dict(title='Fight Night',slug='fight-night',label='Fight Night',url='https://example.org',
                    bouts=[])
        story = dict(title='Card announced',link='https://example.org/story', publisher='Local sports',
                     event_tags=[])
        with patch('app.event_article_feed', return_value=(card, [])):
            page = self.page('/events/fight-night')
            self.assertEqual(page.select_one('.event-banner .event-page-label').text, 'EVENT PAGE')
            self.assertEqual(page.select_one('.event-banner h1').text, 'Fight Night')
            self.assertIn('No public bout lineup', page.select_one('.fight-rail').text)
            self.assertIn('No interviews or articles', page.select_one('.fight-reads').text)
            self.assertFalse(page.select('.fight-detail, .fight-row, .fight-scroll, .fight-clips'))
        with patch('app.event_article_feed', return_value=(card, [story])):
            page = self.page('/events/fight-night')
            self.assertEqual(page.select_one('.event-stories-title h3').text, 'Articles')
            self.assertEqual(page.select_one('#event-stories .story-title')['href'], story['link'])
            self.assertIn(story['publisher'], page.select_one('.fight-credit').text)
            missing = self.page('/events/fight-night?matchup=withdrawn')
            self.assertIsNotNone(missing.select_one('.fight-missing:not([hidden])'))
            self.assertEqual(missing.select_one('#event-stories .story-title').text, story['title'])

    def test_ufc_deep_link(self):
        card = dict(title='Fight Night',slug='fight-night',label='Fight Night',url='https://example.org',
                    bouts=[dict(red={'name':r},blue={'name':b}) for r,b in (self.pair,self.other)])
        with patch('app.event_article_feed',return_value=(card,[])):
            link = self.page('/events/fight-night').select('.fight-row')[1]['href']
            self.assertIn(self.other[0],self.page(link).select_one('.fight-panel:not([hidden])').text)

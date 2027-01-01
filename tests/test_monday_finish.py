from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_events import PACIFIC
from app import create_app
from monday_finish import edition, ranking, standings
from nationwide import NationwideStore, process_one, save_scan, scan
from weekly_publication import (completed_week, latest_week, load_sheets, publish_week, queue_open_results,
                                week_and_archive)


MONDAY = datetime(2026, 12, 21, 9, tzinfo=PACIFIC)
END = date(2026, 12, 20)


def sheet(code='tx', **changes):
    bouts = [dict(winner=code+' Lee', loser=code+' Price', method='Submission (armbar)', round=1, time='0:18'),
             dict(winner=code+' Smith', loser=code+' De Long', method='TKO', round=3, time='1:19'),
             dict(winner=code+' Pope', loser=code+' Dia', method='Split decision', round=3, time='3:00')]
    result = dict(slug=code, state=code, date='2026-12-19', event=code+' FC 12', complete=True,
                  url='https://example.org/'+code, source='Commission', bouts=bouts)
    return dict(result, **changes)


class FinishTests(TestCase):
    def test_bad_weekly_copy_uses_verified_results_without_changing_ranks(self):
        filler = 'To see where the corners split, you had to read the gym names.'
        issue = edition([sheet()], END, dict(headline=filler, states={'tx': ['Texas', filler]},
                                             awards=[['Fight of the week', 'Lee', filler]]))
        self.assertNotIn(filler, json.dumps(issue))
        self.assertEqual(issue['rows'][0]['name'], 'Texas')
        self.assertTrue(issue['rows'][0]['body'])

    def test_monday_cutover_uses_pacific_in_winter_and_summer(self):
        for when in (MONDAY, datetime(2027, 7, 5, 9, tzinfo=PACIFIC)):
            self.assertEqual(completed_week(when.astimezone()), when.date() - timedelta(days=1))
            self.assertEqual(completed_week(when.astimezone() - timedelta(seconds=1)), when.date() - timedelta(days=8))

    def test_score_mixed_results_no_contests_and_draws(self):
        card = sheet()
        row, = ranking([card], END)
        self.assertEqual(row['marks'], dict(matchmaking=17.5, strength=12.5, competition=13.75, upset=0, activity=.75))
        self.assertEqual(row['score'], 44.5)
        for i, method in enumerate(('No contest', 'Draw', 'KO')):
            card['bouts'].append(dict(winner=f'Side {i}', loser='Other', method=method,
                                      sport=('boxing','mma','kickboxing')[i]))
        card['bouts'][0]['time'] = '0:00'
        row, = ranking([card], END)
        self.assertEqual((row['total'], row['finishes'], row['judged']), (4, 2, 2))

    def test_rejects_partial_unconfirmed_ineligible_and_wrong_week(self):
        for change in (dict(complete=False), dict(event='UFC 400'), dict(url=''), dict(date='2026-12-13'),
                       dict(date='2026-12-21'), dict(state='xx'), dict(bouts=sheet()['bouts'][:2])):
            self.assertIsNone(edition([sheet(**change)], END))
        for change in (dict(winner='TBA'), dict(method='KO pending'), dict(time='0:99'),
                       dict(winner_id='registry:1234', loser_id='registry:1234')):
            card = sheet()
            card['bouts'][0].update(change)
            self.assertIsNone(edition([card], END))
        self.assertEqual(edition([sheet(bouts=[dict(b, method='Decision') for b in sheet()['bouts']])], END)['finishes'], 0)

    def test_provisional_needs_half_the_listed_mma_bouts_and_at_least_three_per_card(self):
        for code in ('ca', 'id', 'nj', 'tx'):
            card = sheet(code, complete=False, listed_count=6)
            issue = edition([card], END)
            self.assertTrue(issue['provisional'])
            result, = issue['rows'][0]['cards']
            self.assertEqual((result['verified_count'], result['listed_count']), (3, 6))
            self.assertEqual(issue['total'], 3)
            self.assertNotIn('verified_count', card)
            for listed in (7, 2, None, '6', 6.0, True):
                self.assertIsNone(edition([dict(card, listed_count=listed)], END))
            for change in (dict(method='No contest'), dict(sport='boxing'), dict(method='TBD')):
                bouts = [dict(card['bouts'][0], **change), *card['bouts'][1:]]
                self.assertIsNone(edition([dict(card, listed_count=4, bouts=bouts)], END))
            duplicate = dict(card, bouts=card['bouts'][:2] + [card['bouts'][0]])
            self.assertIsNone(edition([duplicate], END))
        # Two incomplete cards with only two verified fights each cannot pool eligibility.
        short = dict(complete=False, listed_count=4, bouts=sheet()['bouts'][:2])
        self.assertIsNone(edition([sheet(**short), sheet(slug='other', url='https://example.org/2',
                                                         **dict(short, bouts=sheet('zz')['bouts'][:2]))], END))

    def test_complete_copy_wins_over_longer_partial_copy_from_same_tier(self):
        official = sheet()
        partial = sheet(slug='alias', url='https://example.org/alias', complete=False, listed_count=5,
                        bouts=official['bouts'] + [sheet('zz')['bouts'][0]])
        for reports in ([partial, official], [official, partial]):
            issue = edition(reports, END)
            self.assertFalse(issue.get('provisional'))
            self.assertEqual((issue['cards'], issue['total']), (1, 3))

    def test_mixed_card_needs_three_mma_fights_and_cannot_use_boxing_for_awards(self):
        mixed = sheet(promoter='Mixed Promotions')
        mixed['bouts'][0].update(sport='boxing', method='KO', winner='Boxing Winner',
                                 winner_record='1-8-0', loser_record='8-1-0')
        self.assertIsNone(edition([mixed], END))
        mixed['bouts'].append(dict(winner='MMA Winner', loser='MMA Opponent', method='Decision'))
        issue = edition([mixed], END)
        card = issue['rows'][0]['cards'][0]
        self.assertEqual((issue['total'], issue['finishes'], card['finishes']), (3, 1, 1))
        self.assertEqual(card['competition']['score'], issue['rows'][0]['score'])
        self.assertEqual(card['competition']['marks']['upset'], 0)
        self.assertNotIn('Boxing Winner', str(issue))
        self.assertEqual(len(mixed['bouts']), 4)

    def test_matchmaker_award_highlights_a_bout_without_disclosing_score_weights(self):
        show = sheet(promoter='Local Fights')
        for bout in show['bouts']:
            bout.update(winner_record='6-0-0', loser_record='0-6-0')
        show['bouts'][-1]['loser_record'] = '6-0-0'
        awards = edition([show], END)['awards']
        award, = [a for a in awards if a[0] == 'Matchmaker of the week']
        self.assertEqual(award[1], 'Local Fights')
        self.assertIn('tx Pope beat tx Dia', award[2])
        self.assertNotIn('points', award[2])

    def test_bare_knuckle_aliases_are_excluded_without_blocking_regional_florida_mma(self):
        mma = sheet('fl', event='Miami MMA', promoter='Local Fighting Championship', sport_label='Pro MMA')
        self.assertEqual(edition([mma], END)['total'], 3)
        for key, value in [('event', 'BKFC 97'), ('event', 'Bareknuckle MMA'),
                           ('event', 'Gamebred FC 13: Miami Mayhem'), ('promoter', 'GAMEBRED FIGHTING CHAMPIONSHIP'),
                           ('sport_label', 'Pro Bare-Knuckle MMA'), ('sport_label', 'Bare Knuckle Boxing')]:
            with self.subTest(field=key, value=value):
                self.assertIsNone(edition([dict(mma, **{key: value})], END))

    def test_commission_overrules_longer_registry_copy_and_preserves_card_link(self):
        listing = sheet(source='Combat Registry')
        listing['bouts'].append(dict(winner='Another Fighter', loser='Other Name', method='KO'))
        official = sheet(event='Commission event 15', slug='', authority='commission',
                         url='https://www.tdlr.texas.gov/sports/results/card.pdf')
        official['bouts'][0].update(winner='tx Price', loser='tx Lee')
        for copies in ([listing, official], [official, listing]):
            row, = ranking(copies, END)
            self.assertEqual(row['total'], 3)
            self.assertEqual(row['quickest']['winner'], 'tx Price')
            self.assertEqual(row['cards'][0]['url'], official['url'])
            self.assertEqual(row['cards'][0]['slug'], 'tx')

    def test_only_one_copy_per_card_across_sources_aliases_and_names(self):
        primary = sheet('ut', slug='ut-fierce-fc-55')
        alias = sheet('ut', slug='ut-event-c5910a', url='https://example.org/duplicate', event='Alternate')
        related = sheet('ut', slug='ut-event-cfc017029da4a6b675', url='https://example.org/other',
                        event='Another listing', bouts=sheet('zz')['bouts'])
        issue = edition([alias, related, primary, primary], END)
        self.assertEqual((issue['cards'], issue['total']), (1, 3))
        self.assertIn('by split decision', issue['rows'][0]['body'])

    def test_irving_doubleheader_keeps_both_texas_permits(self):
        # Texas used the same promoter, city and date on these two result sheets.
        def permit(number, path, rows):
            return sheet(slug='', date='2026-03-21', event='Lone Star Fight League', city='Irving',
                         authority='commission', source=f'Texas event {number}',
                         url=f'https://www.tdlr.texas.gov/sports/results/2026-03-21-{number}-{path}.pdf',
                         bouts=[dict(winner=w, loser=l, method=m, round=r, time=t, sport='mma')
                                for w, l, m, r, t in rows])

        first = permit('20260114', 'lone-star-fight-league-irving', [
            ('Tommy Bryant', 'Duncan Paine', 'Unanimous decision', 3, ''),
            ('Josh Wesley', 'Mason Fuller', 'TKO', 2, '1:44')])
        second = permit('20260123', 'lone-star-fight-league-second-show-irving', [
            ('Calipso Sanders', 'Cutter Lee', 'KO', 2, '2:12'),
            ('Logan Targete', 'Wilmar Noriega', 'TKO', 3, '2:09'),
            ('Luis Manqueros', 'Dexter Gabrillo', 'TKO', 2, '2:06'),
            ('Precious Essien', 'Winston Lopez', 'TKO', 1, '2:57')])
        for copies in ([first, second], [second, first, second]):
            issue = edition(copies, date(2026, 3, 22))
            self.assertEqual((issue['cards'], issue['total'], issue['finishes']), (2, 6, 5))
            self.assertEqual(issue['rows'][0]['score'], 44.0)

    def test_shared_title_and_fighter_still_identify_copy_with_variant_spellings(self):
        primary = sheet()
        copy = sheet(slug='other', url='https://example.org/other')
        for bout in copy['bouts']:
            bout['loser'] += ' Jr.'
        issue = edition([primary, copy], END)
        self.assertEqual((issue['cards'], issue['total']), (1, 3))


class WeeklyPublicationTests(TestCase):
    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(path/'regional.db', sqlite=True)
        self.store.initialize()
        self.app = create_app(path/'news.db', discussion_database_url='')
        self.app.extensions['nationwide'] = self.store
        self.app.testing = True
        self.client = self.app.test_client()
        self.enterContext(patch.dict(os.environ, {'NATIONWIDE_AUTO_PUBLISH': '1', 'REGIONAL_RANKINGS_PUBLIC': '0'}))
        self.enterContext(patch('nationwide.fetch_html', side_effect=AssertionError('Unexpected fetch')))

    def collect(self, result, now, **metadata):
        card = dict(state=result['state'], category='mma', name=result['event'], date=result['date'],
                    venue='Arena', url=result['url'], source=result['source'], **metadata)
        stamp = int(now.timestamp())
        save_scan(self.store, result['state'], {result['slug']: card}, stamp)
        with patch('nationwide.read_results', return_value=result) as reader:
            self.assertTrue(process_one(self.store, now=stamp))
            reader.assert_called_once()

    def test_inaugural_copy_ranking_and_spotlight(self):
        path = '/regional/monday-finish'
        self.assertEqual(self.client.get(path).status_code, 404)
        pick = '/regional/events/ut-fierce-fc-55/stories/talon-carvalho-three-opponents-fierce-55'
        self.app.extensions['regional_spotlight'].save([pick], expected=None)
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=2)))
        self.assertFalse(publish_week(self.store, MONDAY - timedelta(hours=1)))
        issue, archive = week_and_archive(self.store, '2026-12-13')
        self.assertEqual(len(archive), 1)
        self.assertEqual([r['code'] for r in issue['rows']], 'or wi mn ca ut mo nj pa tx oh'.split())
        self.assertEqual((issue['states'], issue['cards'], issue['total'], issue['finishes']), (12, 15, 148, 89))
        self.assertEqual(issue['rows'][0]['score'], 55.4)
        self.assertEqual(issue['awards'][0][1], 'Kristian Polycarpe vs. Ryan Jaspan')
        spotlight = BeautifulSoup(self.client.get('/regional').data, 'html.parser').select_one('#national-spotlight')
        self.assertTrue(spotlight.select_one(f'a[href="{pick}"]'))
        response = self.client.get(path, follow_redirects=True)
        self.assertEqual(response.request.path, path + '/2026-12-13')
        self.assertEqual(spotlight.select_one('.atlas-weekly a')['href'], response.request.path)
        soup = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual(len(soup.select('.mf-board svg a')), issue['states'])
        self.assertEqual(len(soup.select('.mf-board svg text')), 10)
        for link in soup.select('.mf-board svg a'):
            self.assertIsNotNone(soup.find(id=link['href'][1:]))
        self.assertEqual(len(soup.select('.mf-nav a')), issue['states'])
        self.assertEqual(len(soup.select('#mf-points tbody tr')), 10)
        for row in issue['others']:
            self.assertTrue(soup.select_one(f'.mf-nav a[href="#{row["code"]}"]'))
            self.assertFalse(soup.select_one(f'#mf-points a[href="#{row["code"]}"]'))
        self.assertEqual(len(soup.select('.mf-lineups')), issue['states'])
        self.assertEqual(len(soup.select('.mf-lineups h4')), issue['cards'])
        self.assertEqual(len(soup.select('.mf-lineups li')), issue['total'])
        self.assertTrue(soup.select_one('.mf-lineups h4 a[href="/regional/events/or-rumble-at-the-roseland-136"]'))
        self.assertIn('Conflict MMA 74', soup.select_one('.mf-more').get_text())
        self.assertEqual(len(soup.select('.mf-more .mf-lineups li')), 10)
        self.assertIn('Oregon', soup.h1.get_text())
        self.assertIn('55.40 points', soup.select_one('#or .mf-stat').get_text())
        self.assertIn('Michael Davtyan (4–1–0)', soup.select_one('#or .mf-lineups').get_text())
        self.assertIn('Aiden Ellis (0–0–0)', soup.select_one('#tx .mf-lineups').get_text())
        self.assertFalse(soup.select('#scoring, a[href="#scoring"], .mf-points, .mf-checks, .mf-sources'))
        for link in soup.select('#finish a[href]'):
            if not link.find_parent(class_='share-link'):
                self.assertRegex(link['href'], r'^(?:#|/regional(?:/|#))')
        self.assertFalse(soup.select('.mf-ratings, .mf-context, a[href*="/regional/rankings"]'))
        self.assertEqual(soup.select_one('.mf-season tbody th').text, 'Oregon')
        self.assertIsNone(spotlight.select_one('.atlas-weekly p'))
        self.assertNotIn('/regional/rankings', str(spotlight))
        visible = soup.select_one('#finish').get_text(' ', strip=True).lower()
        for removed in ('how we score', 'how oregon scored', 'matchmaking', 'strength of field', 'score breakdown',
                        'commission', 'combat registry', 'tapology', 'camo', 'where we check', 'result sheets',
                        'florida', 'malik lewis', 'julio solis', 'rebekah robinson', 'welterweight rankings',
                        'jacob thrall', 'weight-class ranking', 'promoter rankings', 'fighter rankings'):
            self.assertNotIn(removed, visible)
        for target in ('', '?view=promoters', '/2026-12-13', '/2026-12-13?status=new'):
            self.assertEqual(self.client.get('/regional/rankings'+target).status_code, 404)
        with patch.dict(os.environ, {'REGIONAL_RANKINGS_PUBLIC': '1'}):
            enabled = BeautifulSoup(self.client.get(response.request.path).data, 'html.parser')
            self.assertEqual(len(enabled.select('.mf-ratings a')), 3)
            for link in enabled.select('.mf-ratings a'):
                self.assertEqual(self.client.get(link['href']).status_code, 200)
        shows = {c['event']: c for r in issue['rows'] + issue['others'] for c in r['cards']}
        self.assertEqual((len(shows['Fight Club OC']['bouts']), shows['Fight Club OC']['finishes']), (1, 0))
        self.assertEqual(len(shows['Fusion Fight League: Season’s Beatings']['bouts']), 5)
        self.assertTrue(all(b['sport'] == 'mma' for c in shows.values() for b in c['bouts']))
        self.assertEqual(self.client.get(path + '/2026-12-20').status_code, 404)

    def test_weekly_discussion_follows_the_edition_and_only_accepts_published_articles(self):
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        path = '/regional/monday-finish/2026-12-13'
        response = self.client.get(path)
        self.assertTrue(response.cache_control.no_store)
        page = BeautifulSoup(response.data, 'html.parser')
        self.assertIsNone(page.select_one('.mf-credit a[href="#discussion"]'))
        self.assertEqual(page.select_one('#discussion')['data-draft-path'], path)
        self.assertEqual(page.select_one('#discussion form')['action'], path + '/comments#discussion')
        self.assertEqual(page.select_one('#discussion-heading').text, 'Article discussion')
        data = dict(csrf=page.select_one('#discussion [name=csrf]')['value'], display_name='Reader',
                    body='My vote is <b>Oregon</b>.')
        self.assertEqual(self.client.post(path + '/comments', data=dict(data, body=' ')).status_code, 422)
        missing = '/regional/monday-finish/2026-12-20/comments'
        self.assertEqual(self.client.post(missing, data=data).status_code, 404)
        for notice in ('Your comment is posted.', 'You already submitted this comment.'):
            post = self.client.post(path + '/comments', data=data)
            self.assertEqual(post.status_code, 303)
            self.assertTrue(post.location.startswith(path + '?comment_receipt='))
            self.assertTrue(post.location.endswith('#discussion'))
            self.assertIn(notice, self.client.get(post.location).get_data(as_text=True))
        self.assertFalse(publish_week(self.store, MONDAY))
        self.collect(sheet(), MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        self.assertEqual(self.client.post(missing, data=data).status_code, 400)
        reader = self.app.test_client()
        self.assertNotIn(b'My vote', reader.get('/regional/monday-finish', follow_redirects=True).data)
        self.assertIn(b'My vote is &lt;b&gt;Oregon&lt;/b&gt;.', reader.get(path).data)
        store = self.app.extensions['regional_discussions']
        comment, = store.recent()
        self.assertEqual(comment.thread_title, page.h1.get_text())
        self.assertTrue(store.remove(comment.id))
        self.assertNotIn(b'My vote', reader.get(path).data)

    def test_year_end_leads_the_map_without_scoring_a_third_week(self):
        base = '/regional/monday-finish'
        special = base + '/2026-year-end'
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        self.assertEqual(self.client.get(special).status_code, 404)
        summary = dict(sport='mma', end='2026-12-20', headline='Idaho edges California by 0.65 points',
                       total=45, finishes=29, states=4, provisional=True,
                       rows=[dict(code=c, rank=i) for i, c in enumerate(('id', 'ca', 'nj', 'wa'), 1)])
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_weekly(week_end, checked, summary, edition) VALUES (?,?,?,?)',
               (summary['end'], int(MONDAY.timestamp()), json.dumps(summary), '{}'))
        pick = '/regional/events/ut-fierce-fc-55/stories/talon-carvalho-three-opponents-fierce-55'
        self.app.extensions['regional_spotlight'].save([pick], expected=None)
        spot = BeautifulSoup(self.client.get('/regional').data, 'html.parser').select_one('#national-spotlight')
        self.assertEqual(spot.select_one('.atlas-weekly h3 a')['href'], special)
        self.assertEqual(spot.select_one('.atlas-week-link')['href'], special + '#rankings')
        self.assertEqual(spot.select_one('.atlas-weekly + .atlas-spotlight-grid h3 a')['href'], pick)
        self.assertNotIn('193 MMA fights · 118 finishes · 12 ranked states', spot.get_text(' ', strip=True))
        self.assertEqual(self.client.get(base).location, special)
        self.assertEqual(self.client.get(base + '/2026-12-27').location, special)
        page = BeautifulSoup(self.client.get(special).data, 'html.parser')
        self.assertEqual(page.h1.get_text(), 'California Took First Without Winning a Week')
        self.assertIn('Written by Mike Thompson', page.select_one('.article-byline').text)
        self.assertNotIn('staff pen name', page.get_text())
        self.assertEqual(page.select_one('meta[name="author"]')['content'], 'Mike Thompson')
        self.assertIn('Portland saw to that.', page.get_text())
        self.assertEqual(page.select_one('#discussion form')['action'], special + '/comments#discussion')
        data = dict(csrf=page.select_one('#discussion [name=csrf]')['value'],
                    display_name='Virginia fan', body='Virginia gets my vote.')
        sent = self.client.post(special + '/comments', data=data, follow_redirects=True)
        self.assertIn(b'Your comment is posted.', sent.data)
        self.assertNotIn(b'Virginia gets my vote.', self.client.get(base + '/2026-12-13').data)
        self.assertEqual(len(page.select('#rankings tbody tr')), 12)
        self.assertEqual(page.select_one('#rankings #ca td:last-child').text, '16')
        self.assertEqual(page.select_one('#rankings #or td').text, '3')
        archive = BeautifulSoup(self.client.get(base + '/archive/2026').data, 'html.parser')
        self.assertEqual([a['href'] for a in archive.select('.mf-editions a')],
                         [special, base + '/2026-12-20', base + '/2026-12-13'])
        self.assertIn('2 weeks counted', archive.get_text())
        self.assertEqual(latest_week(self.store)['end'], '2026-12-20')
        # A new scored edition takes over the slot while the year-end link stays live.
        with patch('weekly_publication._competition_cards', return_value=[sheet('tx', date='2027-01-02')]):
            self.assertTrue(publish_week(self.store, MONDAY + timedelta(weeks=2)))
        self.assertEqual(self.client.get(base).location, base + '/2027-01-03')
        self.assertIn(b'Virginia gets my vote.', self.client.get(special).data)
        self.assertIn(special, self.client.get(base + '/archive/2026').get_data(as_text=True))

    def test_worker_and_late_results_revise_one_issue_preserving_publication_time(self):
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        self.assertFalse(publish_week(self.store, MONDAY))
        self.collect(sheet(), MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        self.assertFalse(publish_week(self.store, MONDAY + timedelta(minutes=1)))
        self.collect(sheet('ca'), MONDAY + timedelta(minutes=2))
        self.assertTrue(publish_week(self.store, MONDAY + timedelta(minutes=3)))
        issue, archive = week_and_archive(self.store, END.isoformat())
        self.assertEqual(len(archive), 2)
        self.assertEqual(issue['published_at'], MONDAY.isoformat())
        self.assertEqual(issue['cards'], 2)
        self.assertEqual(latest_week(self.store)['total'], 6)
        self.assertEqual(standings(archive)[0], ('California', 17))
        page = BeautifulSoup(self.client.get('/regional/monday-finish', follow_redirects=True).data, 'html.parser')
        self.assertEqual(page.select_one('.mf-nav a small').get_text(), '↑3')
        self.assertEqual(len(page.select('.mf-board svg text')), len(standings(archive)))
        self.assertEqual(len(page.select('.mf-board svg .mf-week-outline')), 2)
        self.assertIn('California · Season No. 1, 17 points', page.select_one('.mf-board svg a[href="#ca"]')['aria-label'])
        self.assertIn('Oregon · Season No.', page.select_one('.mf-board svg a[href="#season-or"]')['aria-label'])
        self.assertEqual(page.select_one('#season-or th').get_text(), 'Oregon')
        self.assertIsNone(page.select_one('.mf-nav a[href="#or"]'))
        archived = BeautifulSoup(self.client.get('/regional/monday-finish/2026-12-13').data, 'html.parser')
        self.assertIn('7 points', archived.select_one('.mf-board svg a[href="#ca"]')['aria-label'])
        self.assertIn('Updated', page.get_text())
        self.assertEqual(len(page.select('nav[aria-label="Other editions"] a')), 1)
        self.assertIn('tx FC 12', page.select_one('#tx .mf-lineups').get_text())
        self.assertEqual(len(page.select('.mf-lineups li')), 6)
        self.assertEqual(page.select_one('#tx .mf-lineups li').get_text(' ', strip=True), 'tx Lee vs. tx Price')
        self.assertNotIn('How we score', page.select_one('#finish').get_text())
        self.assertNotIn('example.org', str(page.select_one('#finish')))
        self.assertNotIn('Commission', page.select_one('#finish').get_text())
        self.assertEqual({card['url'] for row in issue['rows'] for card in row['cards']},
                         {'https://example.org/ca', 'https://example.org/tx'})
        self.assertFalse(publish_week(self.store, MONDAY + timedelta(days=7)))

    def publish_two_seasons(self):
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        for offset in range(3):
            day = END + timedelta(weeks=offset)
            cards = [sheet('id', date=day.isoformat()), sheet('nj', date=day.isoformat())]
            with patch('weekly_publication._competition_cards', return_value=cards):
                self.assertTrue(publish_week(self.store, MONDAY + timedelta(weeks=offset)))

    def test_standings_show_two_weeks_and_running_total_through_the_selected_edition(self):
        self.publish_two_seasons()

        def board(week):
            response = self.client.get('/regional/monday-finish/' + week)
            return BeautifulSoup(response.data, 'html.parser')

        def points(page):
            return [[cell.get_text(strip=True) for cell in row.select('th,td')]
                    for row in page.select('#mf-points tbody tr')]

        with patch('weekly_pages.datetime', wraps=datetime) as clock:
            clock.now.return_value = MONDAY + timedelta(days=2)
            current = board('2026-12-20')
            self.assertEqual(current.select_one('.mf-updating time')['datetime'], '2026-12-28T09:00:00-08:00')
            clock.now.return_value = MONDAY + timedelta(weeks=1)
            self.assertFalse(board('2026-12-20').select('.mf-updating'))
        self.assertTrue(current.select_one('#mf-season-view[checked]'))
        self.assertEqual(points(current)[:3], [['1', 'New Jersey', '4', '9', '13'],
                                              ['2', 'Idaho', '—', '10', '10'],
                                              ['2', 'Oregon', '10', '—', '10']])
        self.assertEqual(current.select_one('#mf-week a[href="#id"] span').text, '44.50')
        for link in current.select('.mf-switcher a[href^="#"]'):
            self.assertTrue(current.find(id=link['href'][1:]))
        self.assertEqual([t['datetime'] for t in current.select('#mf-points thead th > time')],
                         ['2026-12-13', '2026-12-20'])
        self.assertFalse(current.select('#mf-points thead a, .mf-switcher .mf-note'))
        archive_link = current.select_one('.mf-switcher a.mf-all-weeks')
        self.assertEqual(archive_link.get_text(strip=True), 'View all weeks')
        self.assertEqual(archive_link['href'], '/regional/monday-finish/archive/2026')
        later = board('2026-12-27')
        self.assertEqual([t['datetime'] for t in later.select('#mf-points time')], ['2026-12-20', '2026-12-27'])
        self.assertEqual(points(later)[0], ['1', 'New Jersey', '9', '9', '22'])
        self.assertEqual(points(board('2027-01-03')), [['1', 'Idaho', '10', '10'], ['2', 'New Jersey', '9', '9']])

    def test_archive_links_every_week_and_resets_the_totals_by_season(self):
        self.publish_two_seasons()
        base = '/regional/monday-finish'

        def archive(path, weeks):
            response = self.client.get(base + '/archive' + path, follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            page = BeautifulSoup(response.data, 'html.parser').select_one('main#finish.mf-archive')
            self.assertEqual(page.select_one('nav.mf-years a[aria-current="page"]')['href'],
                             base + '/archive/' + weeks[0][:4])
            self.assertCountEqual([a['href'] for a in page.select('nav.mf-years a')],
                                  [base + '/archive/2026', base + '/archive/2027'])
            table = page.select_one('table')
            dates = table.select('thead a[href] > time')
            urls = [base + '/' + week for week in weeks]
            self.assertEqual([t['datetime'] for t in dates], weeks)
            self.assertEqual([t.parent['href'] for t in dates], urls)
            self.assertCountEqual([a['href'] for a in page.select('nav.mf-editions a')], urls)
            return [[cell.get_text(strip=True) for cell in row.select('th,td')] for row in table.select('tbody tr')]

        weeks = ['2026-12-13', '2026-12-20', '2026-12-27']
        season = archive('/2026', weeks)
        self.assertIn(b'3 weeks counted', self.client.get(base + '/archive/2026').data)
        self.assertEqual(season[:3], [['1', 'New Jersey', '4', '9', '9', '22'],
                                      ['2', 'Idaho', '—', '10', '10', '20'],
                                      ['3', 'Oregon', '10', '—', '—', '10']])
        for week in weeks:
            response = self.client.get(base + '/' + week)
            self.assertEqual(response.status_code, 200)
            edition = BeautifulSoup(response.data, 'html.parser')
            self.assertEqual(edition.select_one('.mf-line time')['datetime'], week)
        for path in ('', '/2027'):
            self.assertEqual(archive(path, ['2027-01-03']),
                             [['1', 'Idaho', '10', '10'], ['2', 'New Jersey', '9', '9']])

    def test_archive_excludes_withdrawn_and_mixed_editions_and_unknown_years(self):
        path = '/regional/monday-finish/archive'
        self.assertEqual(self.client.get(path).status_code, 404)
        self.publish_two_seasons()
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_weekly SET edition='' WHERE week_end='2027-01-03'")
            summary, issue = db("SELECT summary,edition FROM nationwide_weekly WHERE week_end='2026-12-20'").fetchone()
            db("UPDATE nationwide_weekly SET summary=?,edition=? WHERE week_end='2026-12-20'",
               tuple(json.dumps(dict(json.loads(raw), sport='mixed')) for raw in (summary, issue)))
        response = self.client.get(path, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual([t['datetime'] for t in page.select('.mf-archive table thead time')],
                         ['2026-12-13', '2026-12-27'])
        self.assertEqual([c.get_text(strip=True) for c in page.select('.mf-archive table tbody tr:first-child > *')],
                         ['1', 'New Jersey', '4', '9', '13'])
        self.assertFalse(page.select('a[href$="/2026-12-20"],a[href$="/2027-01-03"]'))
        for year in ('2025', '2027', '20x6', '2026-12-13'):
            with self.subTest(year=year):
                self.assertEqual(self.client.get(path + '/' + year).status_code, 404)

    def test_incomplete_stale_and_cancelled_cards_never_count(self):
        self.collect(sheet(complete=False), MONDAY)
        self.assertFalse(publish_week(self.store, MONDAY))
        self.collect(sheet('ca'), MONDAY)
        self.collect(sheet('ut'), MONDAY)
        with self.store.transaction(write=True) as db:
            self.assertEqual(len(load_sheets(db, END)), 2)
            db("UPDATE nationwide_cards SET fingerprint='different' WHERE slug='ca'")
            db("UPDATE nationwide_cards SET status='cancelled' WHERE slug='ut'")
        self.assertFalse(publish_week(self.store, MONDAY))
        self.assertIsNone(latest_week(self.store))

    def test_recheck_promotes_provisional_then_replaces_it_without_double_counting(self):
        partial = sheet('ca', complete=False, listed_count=6)
        self.collect(partial, MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        self.assertEqual(queue_open_results(self.store, MONDAY), 1)
        self.assertEqual(queue_open_results(self.store, MONDAY), 0)
        before = latest_week(self.store)
        self.assertTrue(before['provisional'])
        page = BeautifulSoup(self.client.get('/regional/monday-finish/2026-12-20').data, 'html.parser')
        self.assertIn('3 of 6 results verified', page.select_one('.mf-partial-card').get_text())
        self.assertTrue(page.select_one('.mf-updating .mf-provisional'))
        self.assertIn(b'Provisional', self.client.get('/regional/monday-finish/archive').data)
        # A different source returning partial evidence must not overwrite a complete result.
        full = sheet('ca', bouts=partial['bouts'] + sheet('zz')['bouts'])
        for index, result in enumerate((full, dict(partial, url='https://example.org/alternate')), 1):
            instant = MONDAY + timedelta(minutes=index)
            with self.store.transaction(write=True) as db:
                db('UPDATE nationwide_cards SET next_check=0')
            with patch('nationwide.read_results', return_value=result):
                self.assertTrue(process_one(self.store, now=int(instant.timestamp())))
            self.assertEqual(publish_week(self.store, instant), index == 1)
            issue, archive = week_and_archive(self.store, END.isoformat())
            self.assertEqual((issue['total'], issue['cards']), (6, 1))
            self.assertEqual(issue['published_at'], before['published_at'])
            self.assertFalse(archive[0]['provisional'])
            self.assertEqual(standings(archive), [('California', 10)])
        self.assertNotIn(b'Provisional', self.client.get('/regional/monday-finish/archive').data)

    def test_cached_gamebred_registry_sheet_cannot_qualify_as_mma(self):
        # Older registry reports can omit the sport label from the calendar.
        self.collect(sheet('fl', event='Gamebred FC Miami Mayhem The Semi-Finals', source='Combat Registry'), MONDAY)
        self.collect(sheet('ca', event='Local Fights', source='Combat Registry'), MONDAY,
                     sport_label='Pro Bareknuckle MMA')
        with self.store.transaction() as db:
            self.assertEqual(load_sheets(db, END), [])
        self.assertFalse(publish_week(self.store, MONDAY))
        self.assertIsNone(latest_week(self.store))

    def test_registry_rescan_keeps_camo_results_when_registry_goes_offline(self):
        # The same California show comes from CAMO first and the Registry second.
        slug = 'mma-local-show'
        camo = 'https://camomma.org/events/local-show'
        registry = 'https://combatreg.com/events/local-show:570c64b8-7fe2-4407-bda8-ff047747e001'
        card = dict(name='Local Show', date='2026-12-19', state='ca', category='mma', venue='Arena',
                    url=camo, source='CAMO bout card')
        calendar = f'<table><tr><td>12/19/2026</td><td>MMA</td><td><a href="{registry}">Local Show</a></td></tr></table>'
        detail = '<table><tr><th>Location:</th><td>Arena, California United States</td></tr></table>'
        before = int((MONDAY - timedelta(days=4)).timestamp())
        save_scan(self.store, 'camo', {slug: card}, before)
        for hour in (1, 2):
            with patch('nationwide.time', return_value=before + 3600 * hour), \
                    patch('nationwide.fetch_html', side_effect=[calendar, detail]):
                scan(self.store, today=date(2026, 12, 17), only_source='combat-registry')
            stored = self.store.card(slug)[1]
            self.assertEqual(stored['url'], registry)
            self.assertEqual(stored.get('lineup_sources'), [['CAMO bout card', camo]])

        page = '''<div><span data-slot="badge">completed</span><span data-slot="badge">amateur</span>
            <h1>Local Show</h1></div><p>When</p><p>Saturday, December 19, 2026</p><h2>Bout Card</h2>'''
        for n in (1, 2, 3):
            page += f'''<div data-slot="card">
                <a href="/fighters/a{n}"><p title="Red Corner">Red Fighter {n}</p></a>
                <div><p>Bout {n}</p><p>185 lbs · 3 × 2:00</p><p>TKO</p><p>R1 · 1:44</p></div>
                <a href="/fighters/b{n}"><span>Winner</span><p title="Blue Corner">Blue Fighter {n}</p></a></div>'''
        with patch('nationwide.fetch_html', side_effect=TimeoutError), \
                patch('finish_results.fetch_html', return_value=page) as fetch:
            self.assertTrue(process_one(self.store, now=int(MONDAY.timestamp())))
            fetch.assert_called_once_with(camo)
        self.assertTrue(publish_week(self.store, MONDAY))
        issue, _ = week_and_archive(self.store, END.isoformat())
        self.assertEqual((issue['total'], issue['finishes'], issue['cards']), (3, 3, 1))
        self.assertEqual(issue['rows'][0]['cards'][0]['url'], camo)

    def test_early_week_card_gets_late_results_until_next_issue(self):
        # A Monday night card may have its results posted on the following Tuesday.
        result = sheet(date='2026-12-14')
        self.collect(result, MONDAY + timedelta(days=1))
        self.assertTrue(publish_week(self.store, MONDAY + timedelta(days=1)))
        self.assertFalse(process_one(self.store, now=int((MONDAY + timedelta(days=7)).timestamp())))

    def test_only_the_original_source_can_revoke_a_verified_sheet(self):
        self.collect(sheet(), MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        for i, url in enumerate((None, 'https://example.org/alternate', sheet()['url']), 1):
            def read(slug, card, *, invalidated):
                if url:
                    invalidated.add(url)
                return None

            later = MONDAY + timedelta(minutes=i)
            with self.store.transaction(write=True) as db:
                db('UPDATE nationwide_cards SET next_check=0')
            with patch('nationwide.read_results', side_effect=read):
                self.assertTrue(process_one(self.store, now=int(later.timestamp())))
            self.assertEqual(publish_week(self.store, later), i == 3)
            self.assertEqual(latest_week(self.store) is None, i == 3)

    def test_last_card_withdrawal_hides_issue_until_results_are_corrected(self):
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        self.collect(sheet(), MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_cards SET status='cancelled' WHERE slug='tx'")
        self.assertTrue(publish_week(self.store, MONDAY + timedelta(minutes=1)))
        self.assertEqual(latest_week(self.store)['end'], '2026-12-13')
        self.assertEqual(self.client.get('/regional/monday-finish/2026-12-20').status_code, 404)
        self.assertEqual(len(week_and_archive(self.store, '2026-12-13')[1]), 1)
        self.collect(sheet('ut'), MONDAY + timedelta(minutes=2))
        self.assertTrue(publish_week(self.store, MONDAY + timedelta(minutes=3)))
        issue, archive = week_and_archive(self.store, END.isoformat())
        self.assertEqual(issue['published_at'], MONDAY.isoformat())
        self.assertEqual([row['code'] for row in issue['rows']], ['ut'])
        self.assertEqual(len(archive), 2)

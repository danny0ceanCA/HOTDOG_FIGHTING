from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from flask import template_rendered

from amateur_coverage import ARTICLES_BY_EVENT, COVERAGE
from interview_preview import create_preview_app
from interview_storage import FighterBrief, Interview, InterviewStore


class LocalInterviewDeskTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    url = '/interview-desk?event=' + slug

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        with patch('interview_preview.settings', return_value=('', '')):
            self.app = create_preview_app(Path(folder) / 'news.db', database_url='')
        self.client = self.app.test_client()
        self.card = COVERAGE[self.slug]
        self.board = self.app.extensions['regional_discussions']
        self.pairs = [pair for red, blue, _, _ in self.card['bouts'] for pair in ((red, blue), (blue, red))]
        with self.client.session_transaction() as session:
            session['interview_owner'] = int(time()) + 600
            session['csrf'] = 'owner-test'

    def desk(self):
        rendered = []

        def capture(sender, template, context, **extra):
            rendered.append((template.name, context['desk']))

        with template_rendered.connected_to(capture, self.app):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(rendered[0][0], 'local_desk.html')
        return rendered[0][1]

    def test_official_banner_on_local_sign_in_and_authenticated_dashboard(self):
        guest = self.app.test_client()
        for path, client in [('/interview-desk/login', guest), (self.url, self.client)]:
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)
                page = BeautifulSoup(response.data, 'html.parser')
                [banner] = page.select('.home-masthead')
                self.assertIsNotNone(banner.select_one('.home-brand[href="/"]'))
                [frank] = page.select('img[src="/static/flying-frank.png"]')
                self.assertEqual(banner.select_one('.home-frank img'), frank)
                self.assertEqual(page.select('h1'), [page.main.h1])
                self.assertFalse(page.select('script[src*="analytics"], script[src^="http"]'))
                self.assertEqual(bool(page.select('.ld-workspace-nav')), client is self.client)

    def test_card_totals_and_activity_cover_previous_matchups_and_only_this_cards_threads(self):
        published_at = '2026-12-04T02:00:00+00:00'
        archived = ('Previous fighter', 'Previous opponent')
        with self.store.card(self.slug, write=True) as items:
            items[self.pairs[0]] = Interview(*self.pairs[0], status='In progress', consented_at=published_at)
            items[self.pairs[1]] = Interview(*self.pairs[1], expires=datetime.now(timezone.utc) - timedelta(days=1))
            items[self.pairs[2]] = Interview(*self.pairs[2], status='Draft ready')
            items[archived] = Interview(*archived, status='Published', title='Former matchup', published_at=published_at)
        fighter, opponent = self.pairs[0]
        self.store.submit_briefs(self.slug, {fighter: FighterBrief(opponent, 'Current brief', date(2026, 12, 3))})
        self.board.submit(self.slug, 'Reader', 'Story comment', 'reader', 'one', thread_key='story:first-time-fan')
        self.board.submit(self.slug, 'Reader', 'Event comment', 'reader', 'two')
        self.board.submit('other-card', 'Reader', 'Other card', 'reader', 'three')
        desk = self.desk()
        stats = desk['stats']
        self.assertEqual([stats[k] for k in ('fighters', 'bouts', 'briefs')], [len(self.pairs), 10, 20])
        self.assertEqual([stats[k] for k in ('reserved', 'remaining', 'expired', 'in_progress', 'drafts', 'published')],
                         [3, 3, 1, 1, 1, 1])
        self.assertEqual([stats['comments'], stats['pending_comments'], stats['articles']],
                         [2, 0, len(ARTICLES_BY_EVENT[self.slug])])
        self.assertEqual(desk['rows'][0]['brief'], 'Current brief')
        self.assertEqual(desk['rows'][0]['verified_on'], date(2026, 12, 3))
        self.assertTrue(desk['rows'][1]['eligible'])
        self.assertFalse(desk['rows'][0]['eligible'])
        self.assertEqual([item.fighter for item in desk['archived']], ['Previous fighter'])
        story = next(s for s in desk['stories'] if s['kind'] == 'Interview')
        self.assertEqual(story['day'], '2026-12-03')
        self.assertEqual(self.client.get(story['href']).status_code, 200)
        history = desk['activity']
        self.assertEqual(sum(x['title'] == 'Comment posted' for x in history), 2)
        self.assertTrue(any(x['href'] and x['href'].endswith('/stories/first-time-fan#discussion') for x in history))
        self.assertFalse(any(x['title'] in ('Invite created', 'Draft created') for x in history))
        self.assertFalse(desk['voice_configured'])

    def test_new_invites_keep_creation_time_and_unavailable_comments_do_not_hide_the_desk(self):
        issued = self.client.post('/interview-desk/' + self.slug + '/invites',
                                  data={'fighters': '0', 'csrf': 'owner-test'})
        self.assertEqual(issued.status_code, 302)
        with patch.object(self.board, 'card_summary', side_effect=sqlite3.OperationalError):
            desk = self.desk()
        self.assertEqual(desk['stats']['invited'], 1)
        self.assertIsNone(desk['stats']['comments'])
        self.assertTrue(desk['rows'][0]['invited_label'])
        activity = [x for x in desk['activity'] if x['title'] == 'Invite created']
        self.assertEqual(len(activity), 1)
        self.assertEqual(activity[0]['href'], '#fighter-0')
        guest = self.app.test_client().get(self.url)
        self.assertEqual(guest.status_code, 302)
        self.assertTrue(guest.location.endswith('/interview-desk/login'))

    def test_finishing_a_consented_interview_adds_a_dated_draft_to_the_owner_desk(self):
        pair = self.pairs[0]
        with self.store.card(self.slug, write=True) as items:
            item = Interview(*pair, status='In progress', consented_at=datetime.now(timezone.utc).isoformat(),
                             voice_start_requested=True, voice_session_id='local-fixture')
            items[pair] = item
        fighter = self.app.test_client()
        with fighter.session_transaction() as session:
            session['csrf'] = 'fighter-test'
            session['fighter_interview'] = [self.slug, *pair, item.nonce]
        response = fighter.post('/interview', data={
            'csrf': 'fighter-test', 'transcript': json.dumps([['Fighter', 'Test answer for the draft.']])
        })
        self.assertEqual(response.location, '/interview/thanks')
        desk = self.desk()
        self.assertEqual((desk['stats']['in_progress'], desk['stats']['drafts']), (0, 1))
        self.assertTrue(desk['rows'][0]['drafted_label'])
        activity = next(entry for entry in desk['activity'] if entry['kind'] == 'draft')
        self.assertIn('Test answer for the draft.', self.client.get(activity['href']).get_data(as_text=True))
        self.assertEqual(fighter.get(activity['href']).status_code, 403)

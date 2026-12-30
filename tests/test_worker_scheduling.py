from datetime import datetime, timedelta
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError

from amateur_events import PACIFIC
from brief_assignments import BriefAssignments, initialize_assignments
from interview_storage import FighterBrief, InterviewStore
from nationwide import (
    HOUR, STATES, NationwideStore, claim, main, next_card_check, process_discovery, process_one,
    retry_source, run_worker, save_scan, scan,
)


class WorkerSchedulingTests(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = NationwideStore(Path(folder) / 'regional.db', sqlite=True)
        self.store.initialize()
        self.now = datetime(2026, 12, 9, 10, tzinfo=PACIFIC)
        self.today = self.now.date()
        self.stamp = int(self.now.timestamp())
        self.enterContext(patch('nationwide.fetch_html', side_effect=AssertionError('Unexpected fetch')))
        self.enterContext(patch('nationwide.fetch_source', side_effect=AssertionError('Unexpected fetch')))
        self.editor = self.enterContext(patch('nationwide.editorial_request', return_value=None))

    def card(self, days):
        day = (self.today + timedelta(days=days)).isoformat()
        return dict(state='tx', category='mma', name='Test MMA', date=day, end_date=day,
                    venue='Test Arena', url='https://example.org/card', source='Official card')

    def test_worker_publishes_a_verified_preview_in_both_sports_for_every_state(self):
        cards = {}
        pages = {}
        for state, name in STATES.items():
            for sport in ('boxing', 'mma'):
                slug = f'{state}-{sport}'
                url = f'https://combatreg.com/events/{slug}'
                cards[slug] = dict(self.card(10), state=state, category=sport, url=url,
                                   name=f'{name} {sport.upper()} Night', source='Combat Registry')
                pages[url] = (f'<div class="event--basic-fight">{sport.upper()}'
                              '<a href="/fighters/red">Alice Red</a><a href="/fighters/blue">Bob Blue</a>'
                              '<div class="col-sm-10">Fight is scheduled for 3 rounds.</div></div>')
        self.assertEqual(len(cards), 100)
        save_scan(self.store, 'combat-registry', cards, self.stamp)
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''), \
                patch('nationwide.fetch_html', side_effect=pages.__getitem__), \
                patch('nationwide.research_briefs', return_value=[]):
            for now in (self.stamp, self.stamp + 48 * HOUR):
                for _ in cards:
                    self.assertTrue(process_one(self.store, now=now))
                self.assertFalse(process_one(self.store, now=now))
                if now == self.stamp:
                    self.assertFalse(self.store.articles())
        articles = self.store.articles()
        self.assertEqual(articles.keys(), cards.keys())
        self.assertEqual(self.store.lineups().keys(), cards.keys())
        for slug, card in cards.items():
            with self.subTest(slug=slug):
                story = articles[slug]['regional-card-preview']
                self.assertIn(card['name'], story['body'])
                self.assertIn('Alice Red vs. Bob Blue', story['body'])

    def test_seed_does_not_disconnect_a_verified_lineup_if_calendar_fails(self):
        card = dict(self.card(12), state='nj', category='boxing', venue='Updated Arena')
        save_scan(self.store, 'nj-usab', {'fixture': card}, self.stamp)
        with patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='0'), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', '')]):
            self.assertTrue(process_one(self.store, now=self.stamp))
        seed = dict(card, venue='Old Arena', curated=True)
        save_scan(self.store, 'existing-cards', {'fixture': seed}, self.stamp + 1)
        save_scan(self.store, 'nj-usab', None, self.stamp + 1, status='http-503')
        self.assertEqual(self.store.card('fixture')[1], card)
        self.assertEqual(self.store.lineup('fixture')[0]['red'], 'Alice Red')
        changed = dict(seed, date=self.card(14)['date'], end_date=self.card(14)['date'])
        save_scan(self.store, 'existing-cards', {'fixture': changed}, self.stamp + 2)
        self.assertIsNone(self.store.lineup('fixture'))

    def test_registry_rescans_keep_matching_official_sources_but_not_after_rescheduling(self):
        official = self.card(12)
        save_scan(self.store, 'promoter', {'fixture': official}, self.stamp)
        registry = dict(official, source='Combat Registry',
                        url='https://combatreg.com/events/example:570c64b8-7fe2-4407-bda8-ff047747e001')
        with patch('nationwide.registry_links', return_value={'test': ()}), \
                patch('nationwide.registry_card', return_value=registry), \
                patch('nationwide.fetch_html', return_value=''), patch('nationwide.curated_cards', return_value=[]), \
                patch('nationwide.time', return_value=self.stamp + 1) as clock:
            for _ in range(2):
                scan(self.store, today=self.today, only_source='combat-registry')
                saved = self.store.card('fixture')[1]
                self.assertEqual(saved['url'], registry['url'])
                self.assertEqual(saved['lineup_sources'], [[official['source'], official['url']]])
                clock.return_value += 1
            registry.update(date=self.card(14)['date'], end_date=self.card(14)['date'])
            scan(self.store, today=self.today, only_source='combat-registry')
            self.assertFalse(self.store.card('fixture')[1].get('lineup_sources'))

    def test_adaptive_checks_cross_midnight_unless_the_card_enters_a_faster_window(self):
        late = int(self.now.replace(hour=23).timestamp())
        for days, hours in ((60, 24), (30, 12), (7, 4), (3, 4), (0, 2), (-2, 4), (-5, 24)):
            with self.subTest(days=days):
                self.assertEqual(next_card_check(self.card(days), late), late + hours * HOUR)
        for days in (41, 31, 8, 1):
            with self.subTest(days=days):
                self.assertEqual(next_card_check(self.card(days), late), late + HOUR)
        ongoing = dict(self.card(-2), end_date=self.card(1)['date'])
        self.assertEqual(next_card_check(ongoing, self.stamp), self.stamp + 2 * HOUR)

    def test_claim_prioritizes_outreach_and_includes_the_ninetieth_day(self):
        cards = {str(days): self.card(days) for days in (0, 6, 7, 40, 41, 90, 91)}
        save_scan(self.store, 'fixture', cards, self.stamp)
        claimed = [claim(self.store, self.stamp, self.today)[0][0] for _ in range(6)]
        self.assertEqual(claimed, ['7', '40', '6', '41', '90', '0'])
        self.assertIsNone(claim(self.store, self.stamp, self.today))

    def test_idle_backoff_is_capped_and_a_card_does_not_starve_other_queues(self):
        stop = Mock()
        stop.is_set.return_value = False
        delays = []

        def record_wait(delay):
            delays.append(delay)
            if len(delays) == 8:
                stop.is_set.return_value = True

        stop.wait.side_effect = record_wait
        with patch('nationwide.process_one', side_effect=[False] * 7 + [True, False]), \
                patch('nationwide.process_discovery', return_value=False) as discovery, \
                patch('nationwide.retry_source', return_value=False) as repairs:
            run_worker(self.store, None, stop)
        self.assertEqual(delays, [15, 30, 60, 120, 240, 300, 300, 15])
        self.assertEqual(discovery.call_count, 9)
        self.assertEqual(repairs.call_count, 9)

    def test_scheduled_and_manual_starts_cannot_duplicate_a_scan(self):
        with patch('sys.argv', ['nationwide.py', 'scan', '--sqlite', str(self.store.database)]), \
                patch('nationwide.NationwideStore', return_value=self.store), \
                patch.object(self.store, 'scan_lock', side_effect=[nullcontext(False), nullcontext(True)]), \
                patch('nationwide.scan') as scan_job:
            main()
            scan_job.assert_not_called()
            main()
            scan_job.assert_called_once_with(self.store)

    def test_unavailable_search_is_retried_until_a_real_empty_result(self):
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_discovery_queue(state, requested) VALUES (?, ?)', ('tx', self.stamp))
        with patch('nationwide.time') as clock:
            for elapsed, delay in ((0, 900), (HOUR, HOUR), (4 * HOUR, 4 * HOUR)):
                clock.return_value = self.stamp + elapsed
                self.assertTrue(process_discovery(self.store))
                clock.return_value += delay - 1
                self.assertFalse(process_discovery(self.store))
                with self.store.transaction() as db:
                    row = db('SELECT requested, lease_until FROM nationwide_discovery_queue').fetchone()
                    self.assertEqual(row, (self.stamp, self.stamp + elapsed + delay))
            self.editor.return_value = {'events': [], 'urls': []}
            clock.return_value += 1
            self.assertTrue(process_discovery(self.store))
            self.assertFalse(process_discovery(self.store))
        self.assertEqual(self.editor.call_count, 4)
        self.assertEqual(self.store.scans()[0][2], 'no-verified-card')

    def test_bad_discovery_response_retries_only_its_state_and_does_not_poison_the_cache(self):
        with self.store.transaction(write=True) as db:
            for state in ('ok', 'tx'):
                db('INSERT INTO nationwide_discovery_queue(state, requested) VALUES (?, ?)', (state, self.stamp))
        self.editor.side_effect = [{'events': [{}]}, {'events': []}, {'events': []}]
        with patch('nationwide.time', return_value=self.stamp) as clock:
            self.assertTrue(process_discovery(self.store))
            self.assertIsNone(self.store.research('mma-source-search-v2:ok'))
            self.assertTrue(process_discovery(self.store))
            self.assertFalse(process_discovery(self.store))
            statuses = {key: status for key, _, status, _ in self.store.scans()}
            self.assertEqual(statuses['ok: MMA web search'], 'search-unavailable')
            self.assertEqual(statuses['tx: MMA web search'], 'no-verified-card')
            clock.return_value += 900
            self.assertTrue(process_discovery(self.store))
            self.assertIsNotNone(self.store.research('mma-source-search-v2:ok'))

    def test_one_malformed_registry_card_does_not_discard_other_states(self):
        def detail(entry):
            if entry == 'broken':
                raise IndexError('Malformed address')
            return dict(self.card(12), slug='other-state')

        with patch('nationwide.registry_links', return_value={'one': 'broken', 'two': 'intact'}), \
                patch('nationwide.registry_card', side_effect=detail), \
                patch('nationwide.fetch_html', return_value=''):
            scan(self.store, today=self.today, only_source='combat-registry')
        self.assertEqual(self.store.card('other-state')[1]['state'], 'tx')

    def test_retry_refetches_only_failed_calendar_and_keeps_previous_cards(self):
        save_scan(self.store, 'tx-usab', {'fixture': self.card(10)}, self.stamp - 1)
        limited = HTTPError('https://example.org', 429, 'Rate limited', {}, None)
        self.addCleanup(limited.close)
        with patch('nationwide.time', return_value=self.stamp) as clock, \
                patch('nationwide.fetch_state_boxing', side_effect=[limited, TimeoutError(), []]) as fetch:
            scan(self.store, only_source='tx-usab')
            self.assertEqual(self.store.scans()[0][2], 'http-429')
            self.assertEqual(self.store.card('fixture')[1], self.card(10))
            for delay in (900, HOUR):
                clock.return_value += delay - 1
                self.assertFalse(retry_source(self.store))
                clock.return_value += 1
                self.assertTrue(retry_source(self.store))
            clock.return_value += 6 * HOUR
            self.assertFalse(retry_source(self.store))
        self.assertEqual(fetch.call_args_list, [call('tx')] * 3)
        self.assertEqual(self.store.scans()[0][2:], ('checked', 0))
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT COUNT(*) FROM nationwide_scan_runs').fetchone()[0], 0)

    def test_temporary_placeholder_on_working_calendar_gets_one_retry(self):
        save_scan(self.store, 'tx-usab', {'fixture': self.card(10)}, self.stamp - 1)
        with patch('nationwide.time', return_value=self.stamp) as clock, \
                patch('nationwide.fetch_state_boxing', side_effect=ValueError('No supported event markup')) as fetch:
            scan(self.store, only_source='tx-usab')
            clock.return_value += 900
            self.assertTrue(retry_source(self.store))
            clock.return_value += 24 * HOUR
            self.assertFalse(retry_source(self.store))
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(self.store.scans()[0][2], 'unsupported-markup')
        self.assertEqual(self.store.card('fixture')[1], self.card(10))

    def test_permanent_errors_and_exhausted_transient_retries_leave_no_jobs(self):
        missing = HTTPError('https://example.org', 404, 'Missing', {}, None)
        self.addCleanup(missing.close)
        errors = [missing, ValueError()] + [TimeoutError() for _ in range(4)]
        with patch('nationwide.time', return_value=self.stamp) as clock, \
                patch('nationwide.fetch_state_boxing', side_effect=errors):
            for source in ('ny-usab', 'tx-usab'):
                scan(self.store, only_source=source)
            scan(self.store, only_source='ca-usab')
            for delay in (900, HOUR, 4 * HOUR):
                clock.return_value += delay
                self.assertTrue(retry_source(self.store))
            clock.return_value += 24 * HOUR
            self.assertFalse(retry_source(self.store))
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT COUNT(*) FROM nationwide_scan_retries').fetchone()[0], 0)

    def test_submitted_brief_wakes_waiting_card_before_paid_search(self):
        slug = 'tx-test-card'
        save_scan(self.store, 'fixture', {slug: self.card(12)}, self.stamp)
        briefs = InterviewStore('', {})
        briefs.submit_briefs(slug, {'Alice Red': FighterBrief('Old Opponent', 'Previous matchup', self.today)})
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1'}), \
                patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', 'MMA')]), \
                patch('nationwide.research_briefs', return_value=[]) as research:
            self.assertTrue(process_one(self.store, now=self.stamp, briefs=briefs))
            self.assertFalse(process_one(self.store, now=self.stamp + 60, briefs=briefs))
            research.assert_not_called()
            updated = {'Alice Red': FighterBrief('Bob Blue', 'Current matchup', self.today)}
            briefs.submit_briefs(slug, updated)
            with self.store.transaction(write=True) as db:
                # Exercise the production wake-up SQL using SQLite's existing write lock.
                def execute(sql, params=()):
                    if 'to_regclass' in sql:
                        return db("SELECT name FROM sqlite_master WHERE name='nationwide_cards'")
                    return db(sql.removesuffix(' FOR UPDATE').replace('%s', '?'), params)

                conn = Mock(execute=execute)
                initialize_assignments(conn)
                assignments = BriefAssignments(conn, postgres=True)
                assignments.now = self.stamp + 120
                assignments.record(slug, list(updated), updated, 'researcher', None)
            self.assertTrue(process_one(self.store, now=self.stamp + 120, briefs=briefs))
            self.assertFalse(research.call_args.kwargs['search_missing'])
            self.assertEqual(research.call_args.args[3], {'Alice Red': 'Current matchup'})
            self.assertIn('regional-card-preview', self.store.articles(slug)[slug])

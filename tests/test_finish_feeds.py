from datetime import date, datetime, timedelta
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from amateur_events import PACIFIC
from finish_feeds import FEEDS, read_feed, refresh_feeds
import finish_promoter
import finish_texas
from nationwide import run_worker
from nationwide_store import NationwideStore
from ufc_events import DocumentRedirects
from weekly_publication import load_sheets, publish_week, week_and_archive


START, END = date(2026, 12, 14), date(2026, 12, 20)
MONDAY = datetime(2026, 12, 21, 9, tzinfo=PACIFIC)
REPORT = 'https://www.lfa.com/local-show-lfa-999/'
LEAD = 'PHOENIX, Arizona (December 19, 2026) — Legacy Fighting Alliance returned for LFA 999.'
INDEX = f'''<meta charset="utf-8"><article><h2 class="entry-title">
<a href="{REPORT}">Jones wins at LFA 999</a></h2><div class="entry-content">{LEAD}</div></article>'''
RECAP = f'''<meta charset="utf-8"><link rel="canonical" href="{REPORT}">
<article><h1 class="entry-title">Jones wins at LFA 999</h1><div class="entry-content">
<p>{LEAD}</p><p>Official LFA 999 Results</p><p>Main Card</p>
<ul><li>Lightweight: Tim Jones defeats Chris Bay via KO, R1 0:26</li>
<li>Featherweight: Joe Wells defeats Ali Cole via Split Decision</li></ul>
<p>Preliminary Card</p><ul><li>Flyweight: Max Yates defeats James Hill via Submission, R3 0:48</li></ul>
</div></article>'''


class WeeklyFeedTests(TestCase):
    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(path/'test.db', sqlite=True)
        self.store.initialize()
        self.enterContext(patch.dict(FEEDS, {key: FEEDS[key] for key in ('tx', 'lfa')}, clear=True))
        self.enterContext(patch.dict(os.environ, {'NATIONWIDE_AUTO_PUBLISH': '1'}))
        self.documents = {finish_promoter.INDEX: INDEX.encode(), REPORT: RECAP.encode()}

        def fetch(url, accept, *, allowed_hosts):
            if url == finish_texas.INDEX:
                raise TimeoutError
            self.assertEqual(allowed_hosts, finish_promoter.DOMAINS)
            return self.documents[url]
        self.fetch = self.enterContext(patch('finish_feeds.fetch_document', side_effect=fetch))

    def test_worker_finds_unlisted_show_and_isolates_failed_feed_with_persistent_backoff(self):
        stop = Mock()
        stop.is_set.return_value = False
        stop.wait.side_effect = lambda _: setattr(stop.is_set, 'return_value', True)
        with patch('nationwide.datetime') as clock, patch('nationwide.prepare_guide_backfill', return_value=set()), \
                patch('nationwide.process_one', return_value=False), patch('nationwide.process_discovery', return_value=False), \
                patch('nationwide.retry_source', return_value=False):
            clock.now.return_value = MONDAY
            run_worker(self.store, None, stop)
        issue, archive = week_and_archive(self.store, END.isoformat())
        self.assertEqual((issue['total'], issue['finishes'], len(archive)), (3, 2, 1))
        self.assertEqual(issue['rows'][0]['cards'][0]['url'], REPORT)
        self.assertEqual(self.fetch.call_count, 3)
        refresh_feeds(self.store, START, MONDAY + timedelta(minutes=45))
        self.assertEqual(self.fetch.call_count, 3)
        refresh_feeds(self.store, START, MONDAY + timedelta(hours=1))
        self.assertEqual(self.fetch.call_count, 4)
        self.assertEqual(self.fetch.call_args.args[0], finish_texas.INDEX)
        self.assertFalse(publish_week(self.store, MONDAY + timedelta(hours=1)))

    def test_reader_update_rechecks_only_affected_source_once(self):
        refresh_feeds(self.store, START, MONDAY)
        self.fetch.reset_mock()
        with patch.dict('finish_feeds.READER_VERSIONS', {'lfa': 2}):
            for minute in (15, 30):
                refresh_feeds(self.store, START, MONDAY + timedelta(minutes=minute))
        self.assertEqual([call.args[0] for call in self.fetch.call_args_list], [finish_promoter.INDEX, REPORT])

    def test_report_correction_updates_same_week_and_temporary_outage_preserves_it(self):
        refresh_feeds(self.store, START, MONDAY)
        self.assertTrue(publish_week(self.store, MONDAY))
        self.documents[REPORT] = RECAP.replace('0:26', '0:36').encode()
        later = MONDAY + timedelta(hours=12)
        refresh_feeds(self.store, START, later)
        self.assertTrue(publish_week(self.store, later))
        with patch('finish_feeds.fetch_document', side_effect=OSError):
            refresh_feeds(self.store, START, MONDAY + timedelta(days=1))
        self.assertFalse(publish_week(self.store, MONDAY + timedelta(days=1)))
        issue, archive = week_and_archive(self.store, END.isoformat())
        self.assertEqual(len(archive), 1)
        self.assertEqual(issue['rows'][0]['quickest']['time'], '0:36')
        self.assertEqual(issue['published_at'], MONDAY.isoformat())
        self.assertEqual(issue['updated_at'], later.isoformat())
        with self.store.transaction() as db:
            self.assertFalse(load_sheets(db, END + timedelta(days=7)))

    def test_distinguishes_retracted_commission_report_from_index_outage(self):
        previous = [dict(date='2026-12-19', url='https://www.tdlr.texas.gov/sports/results/report.pdf')]
        with patch('finish_feeds.fetch_document', return_value=b'<html>Maintenance</html>'):
            result = read_feed('tx', START, END, previous)
            self.assertTrue(result['failed'])
            self.assertEqual(result['sheets'], previous)
        cancelled = b'DATE,PROMOTER,CATEGORY,LOCATION,RESULTS,NOTES\n12/19/2026,Local,Boxing,Austin,,Canceled'
        with patch('finish_feeds.fetch_document', return_value=cancelled):
            self.assertEqual(read_feed('tx', START, END, previous), dict(sheets=[], failed=False))

    def test_result_host_allowlist_applies_to_redirects(self):
        handler = DocumentRedirects(finish_texas.DOMAINS)
        for url in ('http://www.tdlr.texas.gov/', 'https://www.tdlr.texas.gov.example.org/'):
            with self.assertRaises(ValueError):
                handler.redirect_request(None, None, 302, '', {}, url)

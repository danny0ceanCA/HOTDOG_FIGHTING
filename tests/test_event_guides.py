from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from amateur_events import PACIFIC
from event_guides import (GUIDE_KEY, eligible_event, event_evidence, guide_copy, reporting,
                          publish_recent_checks, reviewed_copy, wake_guides, write_guide)
from mma_discovery import candidate_url
from nationwide import DAY, prepare_guide_backfill, process_one, save_scan
from nationwide_store import NationwideStore
from regional_event_aliases import REGIONAL_EVENT_ALIASES


class GuideTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.store = NationwideStore(Path(root) / 'worker.db', sqlite=True)
        self.store.initialize()
        self.today = datetime(2026, 12, 1, 12, tzinfo=PACIFIC)
        self.now = int(self.today.timestamp())
        self.slug = 'harbor-night'
        self.card = dict(slug=self.slug, state='ca', category='mma', name='Harbor Fight Night',
                         date='2027-01-30', venue='Harbor Athletic Club, Oakland, CA',
                         source='Harbor schedule', url='https://example.org/night')
        self.day = 'Harbor Fight Night at Harbor Athletic Club on January 30, 2027.'
        self.fact = 'The old gym across the street will be open for parking.'
        self.html = f'<main><h1>{self.day}</h1><p>{self.fact}</p></main>'
        self.response = dict(title='The Old Gym Gets Parking Duty for Harbor Fight Night',
                             summary='The club has opened its old lot across the street.',
                             paragraphs=[self.day + ' ' + self.fact,
                                'The club moved the boxing ring and the bags to the new building last spring. '
                                'On Saturday the old building will still have a job to do. Drivers headed to the '
                                'new club can leave the car at the old one and cross the street to the front door.'],
                             evidence=[dict(source=0, text=self.day), dict(source=0, text=self.fact)])
        self.html = self.html.replace('</main>', f"<p>{self.response['paragraphs'][1]}</p></main>")
        self.enterContext(patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1', 'OPENAI_API_KEY': ''}))
        self.fetch = self.enterContext(patch('nationwide.fetch_html', return_value=self.html))
        self.search = self.enterContext(patch('nationwide.search_lineup', side_effect=lambda s, k, c, b, t: b))
        self.writer = self.enterContext(patch('nationwide.editorial_request',
                                              side_effect=[self.response, {'approved': True}]))

    def save(self, **kwargs):
        save_scan(self.store, 'test', {self.slug: dict(self.card, **kwargs)}, self.now)

    def test_backfill_once_and_keep_preview_slot_open(self):
        self.save()
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_cards SET next_check=?,status='waiting-lineup'", (self.now + DAY,))
        self.assertEqual(wake_guides(self.store, self.now, self.today.date()), 1)
        self.assertTrue(process_one(self.store, now=self.now))
        article = self.store.articles()[self.slug][GUIDE_KEY]
        self.assertEqual(article['type'], 'Event guide')
        self.assertEqual(article['published_on'], '2026-12-01')
        self.assertEqual(article['sources'], [[self.card['source'], self.card['url']]])
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(wake_guides(self.store, self.now, self.today.date()), 0)
        process_one(self.store, now=self.now + DAY)
        self.assertEqual(self.writer.call_count, 2)
        self.assertEqual(self.store.articles()[self.slug][GUIDE_KEY], article)
        self.writer.side_effect = None
        self.writer.return_value = None
        with patch('nationwide.public_lineup', return_value=[('Alex Red', 'Ryan Blue', 'MMA')]):
            process_one(self.store, now=self.now + 58 * DAY)
        self.assertEqual(set(self.store.articles()[self.slug]), {GUIDE_KEY, 'regional-card-preview'})
        self.save(calendar_visible=False)
        self.assertNotIn(GUIDE_KEY, self.store.articles()[self.slug])

    def test_missing_or_different_details_do_not_qualify(self):
        for bad in ('', 'TBA', 'Venue pending'):
            self.assertFalse(eligible_event(self.slug, dict(self.card, venue=bad)))
        for bad in ('', self.html.replace('30,', '31,'), self.html.replace('Harbor Athletic', 'Union Athletic'),
                    self.html.replace('</main>', 'Alex Red vs. Ryan Blue</main>'),
                    self.html.replace('</main>', 'Event cancelled</main>')):
            self.assertFalse(event_evidence(self.slug, self.card, bad))
        self.assertFalse(eligible_event(next(iter(REGIONAL_EVENT_ALIASES)), self.card))

    def test_window_and_switch(self):
        for days, enabled in ((61, '1'), (0, '1'), (60, '0')):
            day = (self.today + timedelta(days=days)).date().isoformat()
            self.save(date=day)
            with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': enabled}):
                self.assertTrue(process_one(self.store, now=self.now))
        self.writer.assert_not_called()
        self.assertFalse(self.store.articles())

    def test_new_pairing_wins_before_writing(self):
        self.save()
        self.search.side_effect = None
        self.search.return_value = [('Alex Red', 'Ryan Blue', '')]
        process_one(self.store, now=self.now)
        self.assertTrue(self.store.lineups()[self.slug])
        self.search.return_value = None
        process_one(self.store, now=self.now + DAY)
        self.writer.assert_not_called()
        self.assertFalse(self.store.articles())

    def test_lineup_submitted_during_research_prevents_publication(self):
        self.save()
        def during_research(*args, **kwargs):
            self.store.save_outreach_submission(self.slug, 'lineup', 'v1', self.card['date'], {'bouts': ['pair']})
            return dict(title='Article', body='Body', summary='Deck', sources=[])
        with patch('nationwide.guide_copy', side_effect=during_research) as copy:
            process_one(self.store, now=self.now)
            process_one(self.store, now=self.now + DAY)
            copy.assert_called_once()
        self.assertFalse(self.store.articles())

    def test_changed_dates_hide_obsolete_copy(self):
        self.save()
        process_one(self.store, now=self.now)
        self.assertTrue(self.store.articles())
        self.save(date='2027-01-31')
        self.assertFalse(self.store.articles())

    def test_no_spend_on_unchanged_rejected_material_and_retry_after_outage(self):
        request = Mock(side_effect=[None, dict(title=''), dict(title='')])
        def run(offset, html=self.html):
            return guide_copy(self.store, self.slug, self.card, html, self.now + offset, request)
        with self.assertRaises(OSError):
            run(0)
        for offset in (3600, DAY, 2 * DAY):
            self.assertIsNone(run(offset))
        self.assertEqual(request.call_count, 2)
        run(3 * DAY, self.html.replace('parking', 'paid parking'))
        self.assertEqual(request.call_count, 3)

    def test_reject_fabricated_facts_unverified_quotes_and_failed_copy_check(self):
        source = dict(text=self.day + ' ' + self.fact, label='Schedule', url=self.card['url'])
        for changes in (dict(summary='Tickets cost $83.'), dict(summary='Alex Red vs. Ryan Blue'),
                        dict(evidence=[dict(source=0, text=self.fact), dict(source=0, text='Incorrect excerpt.')]),
                        dict(summary='Email hello@example.org'), {}):
            request = Mock(side_effect=[dict(self.response, **changes), {'approved': False}])
            self.assertIsNone(write_guide(request, self.card, [source]))

    def test_roster_filler_cannot_bypass_review_in_either_guide_path(self):
        source = dict(label='Host', url=self.card['url'], text=self.html)
        for line in ('To see where the corners split, you had to read the gym names.',
                     'Strong Style had a Cleveland pairing at welterweight against Black Lotus BJJ.',
                     'You have to scan the bout sheet to see the affiliations.'):
            with self.subTest(line=line):
                draft = dict(self.response, paragraphs=[self.day, self.response['paragraphs'][1], line])
                request = Mock(side_effect=[draft, {'approved': True}])
                self.assertIsNone(write_guide(request, self.card, [source]))
                self.assertEqual(request.call_count, 1)
                item = dict(self.card, end_date=self.card['date'], title='Local news', summary='Akron', body=line, sources=[],
                            lineup_checked_at=self.today.isoformat())
                self.assertIsNone(reviewed_copy(item, self.slug, self.card, self.html, True))
                self.save()
                with patch('event_guides.reporting', return_value={self.slug: item}):
                    self.assertEqual(publish_recent_checks(self.store, self.today, self.today.date()), 0)

    def test_prepared_reporting_is_dated_and_has_sources(self):
        for slug, item in reporting().items():
            if 'hold' in item:
                self.assertFalse(eligible_event(slug, dict(self.card, date=item['date'])))
                continue
            self.assertTrue(item['sources'])
            self.assertTrue(all(label and candidate_url(url)[0] for label, url in item['sources']), slug)
            self.assertGreaterEqual(len(item['body'].split()), 65, slug)
            self.assertIsNone(reviewed_copy(item, slug, item, None, False))
            self.assertIsNone(reviewed_copy(item, slug, dict(item, venue='Other'), self.html, True))

    def test_recent_check_is_idempotent_and_expires_without_moving_the_lineup_queue(self):
        self.save()
        item = dict(self.card, end_date=self.card['date'], lineup_checked_at=self.today.isoformat(),
                    title='Headline', summary='Deck', body='Report', sources=[['Host', self.card['url']]])
        with patch('event_guides.reporting', return_value={self.slug: item}):
            def backfill(seconds):
                return publish_recent_checks(self.store, self.today + timedelta(seconds=seconds), self.today.date())
            self.assertEqual(backfill(-1), 0)
            self.assertEqual(backfill(3600), 0)
            self.assertEqual(backfill(300), 1)
            self.assertEqual(backfill(310), 0)
        with self.store.transaction() as db:
            self.assertEqual(db('SELECT status,next_check FROM nationwide_cards').fetchone(), ('queued', self.now))
        self.assertEqual(self.store.articles()[self.slug][GUIDE_KEY]['body'], 'Report')

    def test_web_calendar_ahead_of_worker_requires_sanction_import(self):
        slug = 'boxing-932465'
        item = dict(reporting()[slug], lineup_checked_at=self.today.isoformat())
        card = {key: item[key] for key in ('state', 'category', 'url', 'name', 'venue', 'date', 'end_date')}
        card.update(slug=slug, source='USA Boxing event listing')
        with patch('nationwide.reporting', return_value={slug: item}), \
                patch('nationwide.fetch_state_boxing', return_value=[card]) as read:
            self.assertEqual(prepare_guide_backfill(self.store, self.today), {slug})
            self.assertEqual(prepare_guide_backfill(self.store, self.today), {slug})
            read.assert_called_once_with('az')
            self.assertEqual(self.store.card(slug)[1], card)
            self.assertEqual(prepare_guide_backfill(self.store, self.today + timedelta(hours=2)), set())
        with patch('event_guides.reporting', return_value={slug: item}):
            self.assertEqual(publish_recent_checks(self.store, self.today, self.today.date()), 1)
            self.assertEqual(self.store.articles()[slug][GUIDE_KEY]['title'], item['title'])

    def test_recent_checks_respect_current_lineups_leases_and_listing_changes(self):
        keys = ['cancelled', 'moved', 'leased', 'known', 'submitted']
        cards = {k: dict(self.card, slug=k) for k in keys}
        checked = {k: dict(c, end_date=c['date'], lineup_checked_at=self.today.isoformat(),
                           title='Headline', summary='Deck', body='Report', sources=[['Host', c['url']]])
                   for k, c in cards.items()}
        cards['cancelled']['calendar_visible'] = False
        cards['moved']['venue'] = 'A different arena'
        save_scan(self.store, 'test', cards, self.now)
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_cards SET lease_until=? WHERE slug='leased'", (self.now + 60,))
            db("INSERT INTO nationwide_lineups VALUES ('known','original',?,?)", ('[{"red":"Red","blue":"Blue"}]', self.now))
        self.store.save_outreach_submission('submitted', 'lineup', 'v1', self.card['date'], {'bouts': ['pair']})
        with patch('event_guides.reporting', return_value=checked):
            pending = set(checked)
            self.assertEqual(publish_recent_checks(self.store, self.today, self.today.date(), pending=pending), 0)
            self.assertFalse(self.store.articles())
            self.assertIn('leased', pending)
            later = self.today + timedelta(minutes=2)
            self.assertEqual(publish_recent_checks(self.store, later, later.date(), pending=pending), 1)
            self.assertEqual(set(self.store.articles()), {'leased'})
            self.assertNotIn('leased', pending)
            self.assertEqual(publish_recent_checks(self.store, later + timedelta(hours=1), later.date(),
                                                   pending=pending), 0)
            self.assertFalse(pending)

from datetime import datetime, timedelta, timezone
import logging
import unittest
from unittest.mock import patch

from interview_articles import process_articles, queue_article
from interview_storage import Interview, InterviewStore


class PublicationRosterTests(unittest.TestCase):
    slug = 'regional-card'
    start = datetime(2026, 12, 4, 19, tzinfo=timezone.utc)
    pair = ('Ashley West', 'Dana North')
    quote = 'Everyone from the gym came early to move chairs.'

    def setUp(self):
        self.event = dict(title='Community Boxing', sport='Amateur Boxing', date='2026-12-12',
                          venue='Sacramento', bouts=[(*self.pair, None, None)])
        self.store = InterviewStore('', {self.slug: self.event})
        self.writer = self.enterContext(patch('interview_articles.request_json', return_value={
            'decision': 'publish', 'headline': 'Two gyms pitch in', 'matchups_mentioned': [list(self.pair)],
            'sections': [dict(kind='paragraph', text='Ashley West and Dana North compete in Sacramento.'),
                         dict(kind='quote', text=self.quote),
                         dict(kind='paragraph', text='The teams arrived early to help.')]}))

    def queue(self, kind):
        fighter, opponent = ('Casey', '') if kind == 'promoter' else self.pair
        item = Interview(fighter, opponent, interview_kind=kind, status='Draft ready', auto_publish_consent=True,
                         transcript=[[kind.title(), self.quote + ' We moved them into place before the doors opened. '
                                      'Our neighbors volunteered all afternoon to make sure every family had a seat.']])
        queue_article(item, self.start)
        with self.store.card(self.slug, write=True) as rows:
            rows[fighter, opponent] = item
        return fighter, opponent

    def tick(self, minutes):
        process_articles(self.store, 'key', 'model', lambda slug: self.event, logging.getLogger(__name__),
                         clock=lambda: self.start + timedelta(minutes=minutes))

    def test_replaced_opponent_before_writing_preserves_interview_without_calling_writer(self):
        pair = self.queue('fighter')
        self.event['bouts'] = [('Ashley West', 'Replacement', None, None)]
        self.tick(0)
        self.writer.assert_not_called()
        self.tick(10)
        self.assertEqual(self.store.publications(), [])
        with self.store.card(self.slug) as rows:
            self.assertEqual(rows[pair].article_state, 'review')
            self.assertIn(self.quote, rows[pair].transcript[0][1])

    def test_replaced_bout_between_writing_and_posting_keeps_both_stories_private(self):
        fighter = self.queue('fighter')
        promoter = self.queue('promoter')
        self.tick(0)
        self.tick(1)
        self.assertEqual(self.writer.call_count, 2)
        self.event['bouts'] = [('Ashley West', 'Replacement', None, None)]
        self.tick(10)
        self.assertEqual(self.store.publications(), [])
        with self.store.card(self.slug) as rows:
            for pair in (fighter, promoter):
                self.assertEqual(rows[pair].article_state, 'review')
                self.assertIn(self.quote, rows[pair].body)

    def test_removed_event_never_creates_an_unreachable_public_article(self):
        self.queue('promoter')
        self.tick(0)
        self.event = None
        self.tick(10)
        self.assertEqual(self.store.publications(), [])

    def test_reordered_bouts_and_reversed_corners_still_publish_on_time(self):
        self.event['bouts'].append(('Morgan', 'Taylor', None, None))
        self.queue('promoter')
        self.tick(0)
        self.event['bouts'] = [('Taylor', 'Morgan', None, None), ('Dana North', 'Ashley West', None, None)]
        self.tick(10)
        self.assertEqual(len(self.store.publications()), 1)
        self.writer.assert_called_once()

    def test_legacy_draft_is_rewritten_from_current_card_before_first_publication(self):
        pair = self.queue('promoter')
        self.tick(0)
        with self.store.card(self.slug, write=True) as rows:
            rows[pair].article_card = None
            rows[pair].title = 'Earlier headline'
        self.tick(10)
        self.assertEqual(self.store.publications(), [])
        self.tick(11)
        self.tick(12)
        self.assertEqual(self.writer.call_count, 2)
        [(slug, article)] = self.store.publications()
        self.assertEqual((slug, article.title), (self.slug, 'Two gyms pitch in'))

    def test_fighter_still_publishes_after_an_unrelated_bout_changes(self):
        self.queue('fighter')
        self.tick(0)
        self.event['bouts'].append(('Morgan', 'Taylor', None, None))
        self.tick(10)
        self.assertEqual(len(self.store.publications()), 1)

    def test_promoter_still_publishes_after_an_unmentioned_bout_changes(self):
        self.event['bouts'].append(('Taylor', 'Morgan', None, None))
        self.queue('promoter')
        self.tick(0)
        self.event['bouts'][-1] = ('Taylor', 'Replacement', None, None)
        self.tick(10)
        self.assertEqual(len(self.store.publications()), 1)

    def test_named_pair_is_still_checked_if_the_writer_omits_its_declaration(self):
        self.writer.return_value['matchups_mentioned'] = []
        self.queue('promoter')
        self.tick(0)
        self.event['bouts'] = [('Ashley West', 'Replacement', None, None)]
        self.tick(10)
        self.assertEqual(self.store.publications(), [])

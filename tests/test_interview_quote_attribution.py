from datetime import datetime, timedelta, timezone
import logging
import unittest
from unittest.mock import patch

from interview_articles import article_card, process_articles, queue_article, write_feature
from interview_storage import Interview, InterviewStore


class InterviewQuoteAttributionTests(unittest.TestCase):
    slug = 'community-card'
    event = dict(title='Community Card', bouts=[('Sam West', 'Robin North', None, None)])
    quote = 'Everyone stayed for the last round.'

    def interview(self, kind):
        guest, opponent = ('Casey Lane', '') if kind == 'promoter' else ('Sam West', 'Robin North')
        return Interview(guest, opponent, interview_kind=kind, status='Draft ready', auto_publish_consent=True,
                         transcript=[[kind.title(), self.quote + ' Our teammates waited to help pack up the '
                                      'equipment before going home, and we appreciated them being there after '
                                      'a full day of training.']])

    def generate(self, item, headline, heading='The extra round'):
        feature = dict(decision='publish', headline=headline, matchups_mentioned=[], sections=[
            dict(kind='paragraph', text='The room stayed busy after practice.'),
            dict(kind='heading', text=heading), dict(kind='quote', text=self.quote),
            dict(kind='paragraph', text='The team packed up together.')])
        with patch('interview_articles.request_json', return_value=feature):
            return write_feature('test', 'test', self.slug, self.event, item)

    def test_real_guest_words_cannot_be_attributed_to_someone_else_in_headline_or_heading(self):
        for kind in ('fighter', 'promoter'):
            item = self.interview(kind)
            for title, heading in [(f'Robin North: “{self.quote}”', 'The extra round'),
                                   ('The extra round', f'“{self.quote}” — Robin North'),
                                   (f'{item.fighter} recalls Robin North saying “{self.quote}”', 'The extra round')]:
                with self.subTest(kind=kind, headline=title, heading=heading):
                    self.assertIsNone(self.generate(item, title, heading))

    def test_guest_credited_and_standalone_quotes_still_publish(self):
        for kind in ('fighter', 'promoter'):
            item = self.interview(kind)
            for title in [f'{item.fighter}: “{self.quote}”', f'“{self.quote}” — {item.fighter}',
                          f'“{self.quote}”']:
                with self.subTest(kind=kind, headline=title):
                    self.assertEqual(self.generate(item, title)[0], title)

    def test_already_written_feature_with_wrong_speaker_stays_private_at_publication(self):
        now = datetime(2026, 12, 6, tzinfo=timezone.utc)
        store = InterviewStore('', {self.slug: self.event})
        item = self.interview('fighter')
        queue_article(item, now)
        item.title = 'A team effort'
        item.body = f'The team stayed late.\n\n## Robin North: “{self.quote}”\n\n“{self.quote}”'
        item.article_card = article_card(self.event, item)
        item.article_state = 'written'
        item.article_run_after = item.publish_after
        with store.card(self.slug, write=True) as entries:
            entries[item.storage_pair] = item
        process_articles(store, '', 'test', lambda slug: self.event, logging.getLogger(__name__),
                         clock=lambda: now + timedelta(minutes=10))
        self.assertEqual(store.publications(), [])
        with store.card(self.slug) as entries:
            self.assertEqual(entries[item.storage_pair].article_state, 'review')
            self.assertEqual(entries[item.storage_pair].transcript, item.transcript)

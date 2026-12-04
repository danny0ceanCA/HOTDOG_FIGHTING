from datetime import datetime, timedelta, timezone
import logging
import unittest
from unittest.mock import patch

from interview_articles import process_articles, queue_article, write_feature
from interview_storage import Interview, InterviewStore


class PromoterArticleTests(unittest.TestCase):
    slug = 'community-boxing-night'
    quote = 'The kids from both gyms helped us set up the chairs.'

    def setUp(self):
        self.event = dict(title='Community Boxing Night', sport='Amateur Boxing', date='2026-12-12',
                          venue='Sacramento', bouts=[('Ashley West', 'Dana North', None, None)],
                          fighter_briefs={'Ashley West': 'Private research for the interviewer.'})
        self.item = Interview('Casey Smith', '', interview_kind='promoter', status='Draft ready',
                              promoter_briefing='Private card research for the live interviewer.',
                              auto_publish_consent=True, transcript=[
                                  ('Interviewer', 'What happened while you were setting up?'),
                                  ('Promoter', self.quote + ' They tried every seat in the front row. '
                                   'When their families arrive on Saturday, they know exactly where to send them.'),
                              ])
        self.feature = dict(decision='publish', headline='Two gyms set the table in Sacramento',
                            matchups_mentioned=[['Dana North', 'Ashley West']], sections=[
                                dict(kind='paragraph', text='Local boxers pitched in to get the venue ready.'),
                                dict(kind='quote', text=self.quote),
                                dict(kind='paragraph', text='Ashley West and Dana North are paired on the card.'),
                            ])

    def test_publication_uses_current_card_and_promoter_quotes_at_ten_minutes(self):
        store = InterviewStore('', {self.slug: self.event})
        end = datetime(2026, 12, 4, 21, tzinfo=timezone.utc)
        queue_article(self.item, end)
        with store.card(self.slug, write=True) as entries:
            entries[(self.item.fighter, self.item.opponent)] = self.item

        def run(when):
            process_articles(store, 'test-key', 'test-model', lambda slug: self.event,
                             logging.getLogger(__name__), clock=lambda: when)

        with patch('interview_articles.request_json', return_value=self.feature) as writer:
            run(end)
            _, _, prompt, data, schema = writer.call_args.args
            self.assertIn('Promoter Preview', prompt)
            self.assertEqual(data, dict(event='Community Boxing Night', event_slug=self.slug,
                                        sport='Amateur Boxing', date='2026-12-12', venue='Sacramento',
                                        promoter='Casey Smith', confirmed_matchups=[['Ashley West', 'Dana North']],
                                        transcript=self.item.transcript))
            self.assertIn('matchups_mentioned', schema['required'])
            run(end + timedelta(minutes=9, seconds=59))
            self.assertEqual(store.publications(self.slug), [])
            run(end + timedelta(minutes=10))
            run(end + timedelta(minutes=11))
            writer.assert_called_once()
        [(slug, article)] = store.publications(self.slug)
        self.assertEqual(slug, self.slug)
        self.assertEqual(article.interview_kind, 'promoter')
        self.assertEqual(article.title, self.feature['headline'])
        self.assertIn('“' + self.quote + '”', article.body)

    def test_an_interviewer_quote_or_unlisted_pair_stays_private(self):
        for feature in [
            dict(self.feature, sections=[self.feature['sections'][0],
                                         dict(kind='quote', text=self.item.transcript[0][1]),
                                         self.feature['sections'][2]]),
            dict(self.feature, matchups_mentioned=[['Ashley West', 'Unlisted Fighter']]),
        ]:
            with self.subTest(feature=feature), patch('interview_articles.request_json', return_value=feature):
                self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))

    def test_unverified_quotes_in_public_headlines_and_headings_are_held(self):
        for field, text in [('headline', 'Casey: “The venue backed out last night”'),
                            ('heading', "Why Casey said 'I paid for every seat'"),
                            ('paragraph', "Casey told the crowd 'I paid for every seat'."),
                            ('headline', 'Casey recalls «the venue backed out last night»'),
                            ('headline', 'Casey asks “What happened while you were setting up?”')]:
            feature = dict(self.feature)
            if field == 'headline':
                feature['headline'] = text
            else:
                feature['sections'] = [*feature['sections'], dict(kind=field, text=text)]
            with self.subTest(field=field, text=text), patch('interview_articles.request_json', return_value=feature):
                self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))

    def test_verified_quoted_headline_and_apostrophes_remain_publishable(self):
        feature = dict(self.feature, headline=f'Casey’s card: “{self.quote}”',
                       sections=[dict(kind='heading', text="The teams' setup and Casey's plan"), *self.feature['sections']])
        with patch('interview_articles.request_json', return_value=feature):
            self.assertEqual(write_feature('key', 'model', self.slug, self.event, self.item)[0], feature['headline'])

    def test_already_scheduled_preview_with_an_invented_headline_quote_stays_private(self):
        now = datetime.now(timezone.utc)
        store = InterviewStore('', {self.slug: self.event})
        self.item.title = 'Casey: “The venue backed out last night”'
        self.item.body = 'The teams helped.\n\n“' + self.quote + '”\n\nThey finished before the doors opened.'
        queue_article(self.item, now)
        self.item.article_state = 'written'
        self.item.article_run_after = self.item.publish_after
        with store.card(self.slug, write=True) as entries:
            entries[self.item.fighter, ''] = self.item
        with patch('interview_articles.request_json') as writer:
            process_articles(store, 'key', 'model', lambda slug: self.event, logging.getLogger(__name__),
                             clock=lambda: now + timedelta(minutes=10))
            writer.assert_not_called()
        self.assertEqual(store.publications(self.slug), [])
        with store.card(self.slug) as entries:
            self.assertEqual(entries[self.item.fighter, ''].article_state, 'review')

    def test_promoter_can_preview_event_with_no_confirmed_bouts(self):
        feature = dict(self.feature, matchups_mentioned=[], sections=[
            *self.feature['sections'][:2], dict(kind='paragraph', text='The families will see their work Saturday.')])
        with patch('interview_articles.request_json', return_value=feature):
            result = write_feature('test-key', 'test-model', self.slug, {'title': 'Community Boxing Night'}, self.item)
        self.assertEqual(result[0], feature['headline'])

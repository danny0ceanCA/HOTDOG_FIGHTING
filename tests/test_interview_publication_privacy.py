from datetime import datetime, timedelta, timezone
import logging
import unittest
from unittest.mock import patch

from interview_articles import article_card, process_articles, queue_article, write_feature
from interview_storage import Interview, InterviewStore


class InterviewPublicationPrivacyTests(unittest.TestCase):
    slug = 'sacramento-card'
    quote = 'We practiced the same drill until everyone could do it.'
    event = {'title': 'Sacramento Card', 'bouts': [('Red Corner', 'Blue Corner', None, None)]}

    def setUp(self):
        self.item = Interview('Red Corner', 'Blue Corner', auto_publish_consent=True, status='Draft ready',
                              transcript=[['Fighter', self.quote + ' My teammates stayed after their own session '
                                           'to help me practice it one more time before we all went home.']])
        self.feature = dict(decision='publish', headline='One more round',
                            sections=[dict(kind='paragraph', text='Red Corner stayed after practice.'),
                                      dict(kind='quote', text=self.quote),
                                      dict(kind='paragraph', text='The whole team joined in.')])

    def test_one_rewrite_for_padded_narration_and_recheck_the_replacement(self):
        first = dict(self.feature, headline='To see where the corners split, you had to read the gym names.')
        bad_quote = dict(self.feature, sections=[*self.feature['sections'], dict(kind='quote', text='I never said this.')])
        for rewrite in (self.feature, first, bad_quote):
            with patch('interview_articles.request_json', side_effect=[first, rewrite]) as writer:
                result = write_feature('key', 'model', self.slug, self.event, self.item)
                self.assertEqual(writer.call_count, 2)
                self.assertIn('Write a fresh', writer.call_args.args[2])
                if rewrite is self.feature:
                    self.assertEqual(result[0], self.feature['headline'])
                else:
                    self.assertIsNone(result)

    def test_guest_words_stay_verbatim_but_old_padded_drafts_cannot_publish(self):
        spoken = 'Only time will tell.'
        self.item.transcript.append(['Fighter', spoken])
        self.feature['sections'][1]['text'] = spoken
        with patch('interview_articles.request_json', return_value=self.feature) as writer:
            title, body, card = write_feature('key', 'model', self.slug, self.event, self.item)
            self.assertIn(f'“{spoken}”', body)
            self.assertEqual(writer.call_count, 1)
        store = InterviewStore('', {self.slug: self.event})
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        queue_article(self.item, now)
        self.item.article_state = 'written'
        self.item.article_run_after = self.item.publish_after
        self.item.title, self.item.body, self.item.article_card = title, body + '\n\n' + spoken, card
        pair = self.item.fighter, self.item.opponent
        with store.card(self.slug, write=True) as entries:
            entries[pair] = self.item
        process_articles(store, 'key', 'model', lambda slug: self.event, logging.getLogger(__name__),
                         clock=lambda: now + timedelta(minutes=10))
        self.assertEqual(store.publications(self.slug), [])
        with store.card(self.slug) as entries:
            self.assertEqual(entries[pair].article_state, 'queued')

    def test_private_contact_in_call_holds_interview_before_invoking_writer(self):
        for contact in ('9165550142', '+1 (916) 555-0142', '+44 20 7946 0100', 'me@example.test',
                        'me at example dot com', 'nine one six, five five five, zero one four two'):
            for speaker in ('Fighter', 'Interviewer'):
                item = self.item
                item.transcript.append([speaker, 'My private contact is ' + contact + '.'])
                with self.subTest(contact=contact, speaker=speaker), patch(
                        'interview_articles.request_json', return_value=self.feature) as writer:
                    self.assertIsNone(write_feature('key', 'model', self.slug, self.event, item))
                    writer.assert_not_called()
                item.transcript.pop()

    def test_number_added_by_writer_is_held_in_headline_or_copy(self):
        text = 'Reach the coach at 9165550142'
        for feature in [dict(self.feature, headline=text),
                        dict(self.feature, sections=[*self.feature['sections'], dict(kind='paragraph', text=text)])]:
            with self.subTest(feature=feature), patch('interview_articles.request_json', return_value=feature):
                self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))

    def test_already_written_draft_with_contact_in_source_or_copy_stays_private(self):
        pair = self.item.fighter, self.item.opponent
        store = InterviewStore('', {self.slug: self.event})
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        self.item.title = self.feature['headline']
        for where in ('transcript', 'body'):
            with self.subTest(where=where):
                item = self.item
                item.body = 'The team stayed late.\n\n“' + self.quote + '”\n\nEveryone joined in.'
                if where == 'transcript':
                    item.transcript.append(['Fighter', 'My email is coach@example.test.'])
                else:
                    item.body += ' You can call 9165550142.'
                queue_article(item, now)
                item.article_card = article_card(self.event, item)
                item.article_state = 'written'
                item.article_run_after = item.publish_after
                with store.card(self.slug, write=True) as entries:
                    entries[pair] = item
                process_articles(store, 'key', 'model', lambda slug: self.event, logging.getLogger(__name__),
                                 clock=lambda: now + timedelta(minutes=10))
                self.assertEqual(store.publications(self.slug), [])
                with store.card(self.slug) as entries:
                    self.assertEqual(entries[pair].article_state, 'review')
                if where == 'transcript':
                    item.transcript.pop()

    def test_ordinary_fight_dates_weight_and_rounds_still_publish(self):
        feature = dict(self.feature, headline='Ready for 2026-12-11 at 135 pounds',
                       sections=[*self.feature['sections'], dict(kind='paragraph', text='Bout 10 has 3 two-minute rounds.')])
        with patch('interview_articles.request_json', return_value=feature):
            self.assertEqual(write_feature('key', 'model', self.slug, self.event, self.item)[0], feature['headline'])

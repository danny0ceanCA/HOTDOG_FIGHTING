import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from interview_articles import write_feature
from interview_storage import Interview
from interview_voice import COACH_BRIEF_LIMIT, create_voice_session
from regional_corners import MATCHUP_QUESTION, lineup_corners
from regional_share_kit import share_kit_copy


class CoachInterviewContentTests(TestCase):
    fighter, opponent, coach = 'Alex West', 'Kim North', 'Rae Green'
    slug, card = 'community-fight-night', 'Community Fight Night'
    quote = 'The whole room went quiet when Alex asked to start the round again.'

    def setUp(self):
        self.event = dict(title=self.card, bouts=[(self.fighter, self.opponent, None, None)],
                          fighter_briefs={self.fighter: 'Ask about Tuesday practice.\nSources checked:\nhttps://example.org',
                                          self.opponent: 'Research for the other corner.'})
        self.item = Interview(self.fighter, self.opponent, coach_name=self.coach, interview_kind='coach', transcript=[
            ('Interviewer', 'Was there a moment in camp that surprised you?'),
            ('Coach', self.quote + ' I had never seen that before. We all stayed a few extra minutes afterward.'),
        ])
        self.feature = dict(decision='publish', headline='One extra round for Alex West', sections=[
            dict(kind='paragraph', text='Coach Rae Green remembers a quiet moment during practice with Alex West.'),
            dict(kind='quote', text=self.quote),
            dict(kind='paragraph', text='Green says the room stayed a few minutes longer that night.'),
        ])

    def test_voice_starts_with_the_named_coach_and_only_the_selected_fighters_research(self):
        for brief in (self.event['fighter_briefs'][self.fighter], 'A long note. ' * 700, ''):
            with self.subTest(brief_length=len(brief)):
                event = dict(self.event, interview_kind='coach', coach_name=self.coach, voice_minutes=5,
                             fighter_briefs={self.opponent: 'Research for the other corner.', self.fighter: brief},
                             promoter_briefing='Research for the rest of the card.')
                response = BytesIO(b'{"session":{"id":"live"},"transport":{"sdp":"answer"}}')
                with patch('interview_voice.urlopen', return_value=response) as connect:
                    self.assertEqual(create_voice_session('key', 'offer', self.fighter, self.opponent, event),
                                     ('live', 'answer'))
                session = json.loads(connect.call_args.args[0].data)['session']
                research, greeting = session['input']
                context = json.loads(research['content'][0]['text'])
                self.assertEqual([context[field] for field in ('coach', 'fighter', 'opponent', 'card')],
                                 [self.coach, self.fighter, self.opponent, self.card])
                self.assertEqual(research['role'], 'user')
                self.assertEqual(greeting['role'], 'developer')
                self.assertIn('Welcome the coach by name', greeting['content'][0]['text'])
                self.assertLessEqual(len(context['fighter_brief']), COACH_BRIEF_LIMIT)
                self.assertEqual(bool(context['fighter_brief']), bool(brief))
                if brief.startswith('Ask about'):
                    self.assertEqual(context['fighter_brief'], 'Ask about Tuesday practice.')
                self.assertNotIn('Research for', str(session))
                self.assertNotIn(MATCHUP_QUESTION, session['instructions'])
                self.assertIn('up to 5 minutes', session['instructions'])

    def test_feature_references_the_real_matchup_and_quotes_the_coach(self):
        with patch('interview_articles.request_json', return_value=self.feature) as writer:
            headline, body, card = write_feature('key', 'model', self.slug, self.event, self.item)
        _, _, prompt, data, _ = writer.call_args.args
        self.assertEqual(data, dict(event=self.card, event_slug=self.slug, coach=self.coach, fighter=self.fighter,
                                    opponent=self.opponent, transcript=self.item.transcript))
        self.assertIn('Coach turn', prompt)
        self.assertEqual(card['matchups'], [[self.fighter, self.opponent]])
        self.assertIn('“' + self.quote + '”', body)
        self.assertEqual(headline, self.feature['headline'])
        self.item.title, self.item.body = headline, body
        kit = share_kit_copy(self.item, self.card)
        self.assertEqual(kit['guest'], self.coach)
        self.assertIn(f'“{self.quote}” — {self.coach}', kit['caption'])
        self.assertIn(f'{self.fighter} vs. {self.opponent}', kit['caption'])
        self.assertEqual(kit['kind'], 'Coach interview')
        self.assertEqual(lineup_corners([dict(red=self.fighter, blue=self.opponent)], [self.item]), [])

    def test_changed_matchup_and_misattributed_answers_cannot_generate_a_public_feature(self):
        changed = dict(self.event, bouts=[(self.fighter, 'New opponent', None, None)])
        with patch('interview_articles.request_json') as writer:
            self.assertIsNone(write_feature('key', 'model', self.slug, changed, self.item))
            self.item.transcript.append(('Fighter', 'Words from a different interview.'))
            self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))
            writer.assert_not_called()
        self.item.transcript.pop()
        misattributed = dict(self.feature, headline=f'{self.fighter}: “{self.quote}”')
        with patch('interview_articles.request_json', return_value=misattributed):
            self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))
        self.feature['sections'][1]['text'] = self.item.transcript[0][1]
        with patch('interview_articles.request_json', return_value=self.feature):
            self.assertIsNone(write_feature('key', 'model', self.slug, self.event, self.item))
        self.item.title = self.feature['headline']
        self.item.body = '“' + self.item.transcript[0][1] + '”'
        kit = share_kit_copy(self.item, self.card)
        self.assertEqual(kit['graphic'], self.item.title)
        self.assertFalse(kit['has_quote'])
        self.assertIn('Coach interview with ' + self.coach, kit['caption'])

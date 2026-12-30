from io import BytesIO
import json
import unittest
from unittest.mock import patch

from interview_storage import FighterBrief
from interview_voice import build_promoter_briefing, create_voice_session, PROMOTER_BRIEFING_LIMIT


class PromoterVoiceTests(unittest.TestCase):
    def test_interview_instructions_use_the_card_state_for_each_guest(self):
        for kind, code, state in [('fighter', 'ny', 'New York'), ('coach', 'nv', 'Nevada'),
                                  ('promoter', 'fl', 'Florida'), ('demo', 'ca', 'California')]:
            with self.subTest(kind=kind):
                event = dict(title='Community Fight Night', interview_kind=kind, state=code, coach_name='Rae')
                response = BytesIO(b'{"session":{"id":"call"},"transport":{"sdp":"answer"}}')
                with patch('interview_voice.urlopen', return_value=response) as connection:
                    create_voice_session('test', 'offer', 'Aria', 'Elle', event)
                instructions = json.loads(connection.call_args.args[0].data)['session']['instructions']
                self.assertIn(state, instructions)
                if code != 'ca':
                    self.assertNotIn('California', instructions)

    def test_preparation_uses_both_corners_even_on_large_cards(self):
        pairs = [(f'Red {i}', f'Blue {i}') for i in range(30)]
        card = {'bouts': [(red, blue, 135, None) for red, blue in pairs]}
        briefs = {}
        for red, blue in pairs:
            for name, opponent in ((red, blue), (blue, red)):
                briefs[name] = FighterBrief(opponent, f'Angle for {name}. ' + 'Training and camp. ' * 90)
        notes = build_promoter_briefing(card, briefs)
        self.assertLessEqual(len(notes), PROMOTER_BRIEFING_LIMIT)
        self.assertEqual(notes, build_promoter_briefing(card, dict(reversed(list(briefs.items())))))
        for red, blue in pairs:
            self.assertIn(f'{red} vs. {blue} (135 lb)', notes)
            self.assertIn(f'Angle for {red}.', notes)
            self.assertIn(f'Angle for {blue}.', notes)

    def test_missing_and_stale_briefs_leave_matchup_intact(self):
        event = {'bouts': [('A', 'B', None, None), ('C', 'D', None, None)]}
        briefs = {
            'A': FighterBrief('C', 'Replaced opponent notes.'),
            'B': FighterBrief('A', 'Ask whether the new gym is confirmed. Email coach@example.org. '
                                  'Phone (555) 222-4455.\n\nSources checked 2026-12-01:\nhttps://example.org/record'),
            'Unrelated fighter': FighterBrief('D', 'Other card notes.'),
        }
        notes = build_promoter_briefing(event, briefs)
        self.assertIn('Ask whether the new gym is confirmed.', notes)
        self.assertIn('A vs. B', notes)
        self.assertIn('C vs. D', notes)
        for private_or_stale in ('Replaced', 'Other card', 'coach@example', '555', 'Sources checked', 'https://'):
            self.assertNotIn(private_or_stale, notes)
        self.assertIn('No confirmed bouts', build_promoter_briefing({}, briefs))

    def test_promoter_payload_uses_only_prepared_research_on_connection(self):
        event = {
            'title': 'California Fight Night', 'interview_kind': 'promoter', 'promoter_name': 'Rae',
            'promoter_briefing': 'Bout 1: Aria vs. Elle\nRed: Ask about the home crowd.',
            'fighter_briefs': {'Aria': 'Raw research outside the snapshot.'},
        }
        for minutes in (5, 6, 7):
            with self.subTest(minutes=minutes):
                response = BytesIO(b'{"session":{"id":"call"},"transport":{"sdp":"answer"}}')
                with patch('interview_voice.urlopen', return_value=response) as connection:
                    result = create_voice_session('test', 'offer', 'unused', 'unused', dict(event, voice_minutes=minutes))
                self.assertEqual(result, ('call', 'answer'))
                connection.assert_called_once()
                payload = json.loads(connection.call_args.args[0].data)
                session = payload['session']
                self.assertEqual(payload['transport'], {'type': 'webrtc', 'sdp': 'offer'})
                self.assertIn(f'up to {minutes} minutes', session['instructions'])
                self.assertIn('Promoter Preview', session['instructions'])
                self.assertEqual(session['model'], 'gpt-live-1.1')
                self.assertFalse(session['store'])
                notes, greeting = session['input']
                self.assertEqual(notes['role'], 'user')
                research = json.loads(notes['content'][0]['text'])
                self.assertEqual(research, {'card': event['title'], 'promoter': 'Rae', 'card_notes': event['promoter_briefing']})
                self.assertEqual(greeting['role'], 'developer')
                self.assertIn('Welcome the promoter', greeting['content'][0]['text'])
                self.assertNotIn('Raw research', str(payload))
